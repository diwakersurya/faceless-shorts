#!/usr/bin/env bun
// The web app's server: serves the page, manages a FIFO render queue, draft scripts, uploads, and voice previews.
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { copyFile, mkdir, readdir, rm, stat } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, extname, join, resolve } from "node:path";
import { allowed } from "./access";
import { type Progress, START, buildArgs, failureReason, outputName, parseLine } from "./render";
import {
  type DraftScript,
  type RenderRequest,
  type ReviseScriptRequest,
  type ScriptRequest,
  anyModelFields,
  createStoryboardSchema,
  duplicateStoryboardSchema,
  editModelSchema,
  modelId,
  projectName as projectNameSchema,
  renderRequest,
  reviseScriptSchema,
  scriptRequestSchema,
  settings as settingsSchema,
  storyboardId,
  updateStoryboardSchema,
  uploadName,
  videoName,
  watcherStartSchema,
} from "./shared/schema";
import { StoryboardStore, inferFlow } from "./storyboards";
import { ClipInboxWatcher, WATCHABLE_CLIP_EXTS, buildStandaloneVeoPrompt } from "./watcher";
import app from "./web/index.html";

const UI = resolve(import.meta.dir, "..");
const REPO = resolve(UI, ".."); // the Python tool runs from the repository root
const OUTPUT = join(REPO, "output");
const UPLOADS = join(OUTPUT, ".uploads");
const PROJECTS = join(OUTPUT, ".projects");
const PREVIEWS = join(OUTPUT, ".previews");
const CONFIG = join(UI, "config.json");
const storyboards = new StoryboardStore(join(OUTPUT, ".faceless.sqlite"));
await autoOrganizeFlows();

/** Sorts storyboards saved before flows were tracked into the flow they were made in, from their render files. */
async function autoOrganizeFlows() {
  const unsorted = storyboards.listUnsorted();
  if (!unsorted.length) return;
  const exportEngines = new Map<string, string>(); // project folder -> videoEngine of its newest export
  const exports = existsSync(OUTPUT) ? (await readdir(OUTPUT)).filter((n) => n.endsWith("_project.json")) : [];
  exports.sort((a, b) => a.slice(-28).localeCompare(b.slice(-28))); // by the "YYYYMMDD-HHMMSS_project.json" suffix, oldest first
  for (const name of exports) {
    const data = await Bun.file(join(OUTPUT, name)).json().catch(() => null);
    const dir = typeof data?.project_dir === "string" ? basename(data.project_dir) : "";
    const engine = data?.settings?.videoEngine;
    if (dir && typeof engine === "string") exportEngines.set(dir, engine); // oldest first, so the newest export wins
  }
  for (const sb of unsorted) {
    // Only the old default ("faceless") is in doubt; any other flow was picked on purpose.
    if (sb.flow !== "faceless") {
      storyboards.setFlow(sb.id, sb.flow);
      continue;
    }
    const projDir = `sb-${sb.id.slice(0, 12)}`;
    const dir = join(PROJECTS, projDir);
    const manifest = await Bun.file(join(dir, "visual_manifest.json")).json().catch(() => ({}));
    const manifestEngines = Object.values(manifest as Record<string, { video_engine?: unknown; inputs?: { video_engine?: unknown } }>)
      .map((e) => e?.video_engine ?? e?.inputs?.video_engine)
      .filter((v): v is string => typeof v === "string");
    const files = existsSync(dir) ? await readdir(dir) : [];
    const flow = inferFlow({
      manifestEngines,
      exportEngine: exportEngines.get(projDir) ?? null,
      sceneEngines: sb.script.scenes.map((sc) => sc.video_engine).filter((v): v is string => typeof v === "string" && v.length > 0),
      hasClipsWithoutImages: files.some((f) => f.startsWith("clip_scene_")) && !files.some((f) => /^(image|styled)_scene_/.test(f)),
    });
    storyboards.setFlow(sb.id, flow);
    console.log(`[flows] ${sb.name}${sb.variantLabel ? ` — ${sb.variantLabel}` : ""}: ${flow}`);
  }
}

const defaults = {
  port: 4780,
  host: "127.0.0.1", // answers only on this computer
  python: "python3", // the Python that has faceless_shorts' requirements installed
  allowedHosts: [] as string[],
};
const saved = (await Bun.file(CONFIG).exists()) ? await Bun.file(CONFIG).json() : {};
const cfg: typeof defaults = { ...defaults, ...saved };

const json = (body: unknown, status = 200) => Response.json(body, { status });
const fail = (status: number, message: string) => Object.assign(new Error(message), { status });
const lastLine = (text: string) => text.trim().split("\n").at(-1) ?? "";

async function tailnet(): Promise<{ name: string; bin: string } | { problem: string }> {
  const inApp = "/Applications/Tailscale.app/Contents/MacOS/Tailscale";
  const bin = Bun.which("tailscale") ? "tailscale" : existsSync(inApp) ? inApp : null;
  if (!bin) return { problem: "Tailscale is not installed on this computer. Install it from https://tailscale.com/download and sign in, then run this again." };
  const res = await Bun.$`${bin} status --json`.quiet().nothrow();
  try {
    const status = JSON.parse(res.stdout.toString());
    const name = (status.Self?.DNSName as string | undefined)?.replace(/\.$/, "");
    if (status.BackendState !== "Running") return { problem: "Tailscale is switched off on this computer. Switch it on (and sign in if it asks), then run this again." };
    if (name) return { name, bin };
  } catch {}
  return { problem: "Tailscale is not signed in on this computer. Open Tailscale and sign in, then run this again." };
}

let phone = "";
if (process.argv.includes("--tailnet")) {
  const ts = await tailnet();
  if ("problem" in ts) {
    console.error(ts.problem);
    process.exit(1);
  }
  cfg.allowedHosts = [...cfg.allowedHosts, ts.name];
  phone = `\nFrom a phone on your tailnet: https://${ts.name}/\n  Turn the link on (once):  ${ts.bin} serve --bg ${cfg.port}\n  Turn it off:              ${ts.bin} serve reset`;
}

const pythonEnv = () => ({ ...process.env, PYTHONUNBUFFERED: "1" });

// ---------------------------------------------------------------- choices
let choices: { at: number; value: Record<string, unknown> } | null = null;
async function options() {
  if (choices && Date.now() - choices.at < 30_000) return choices.value;
  const started = `${cfg.python} -m faceless_shorts options`;
  let out: string;
  try {
    const proc = Bun.spawn([cfg.python, "-m", "faceless_shorts", "options"], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
    const [stdout, stderr, code] = await Promise.all([new Response(proc.stdout).text(), new Response(proc.stderr).text(), proc.exited]);
    if (code !== 0) throw new Error(failureReason(stderr.split("\n")));
    out = stdout;
  } catch (e) {
    throw fail(503, `The Python tool did not start (${started}): ${e instanceof Error ? e.message : e}. Install its requirements with: pip install -r requirements.txt`);
  }
  choices = { at: Date.now(), value: JSON.parse(out) };
  return choices.value;
}

// ------------------------------------------------------------------ render + queue
type Job = {
  id: string;
  state: "running" | "done" | "failed" | "cancelled";
  title: string;
  request: RenderRequest;
  startedAt: number;
  finishedAt: number | null;
  progress: Progress;
  log: string[];
  video: string;
  error: string | null;
};
type QueuedJob = {
  id: string;
  title: string;
  request: RenderRequest;
  queuedAt: number;
};

let job: Job | null = null;
let running: Bun.Subprocess | null = null;
const queue: QueuedJob[] = [];

// ------------------------------------------------------------------ websocket
const sockets = new Set<Bun.ServerWebSocket<unknown>>();
let broadcastTimer: ReturnType<typeof setTimeout> | null = null;

function broadcast(payload: Record<string, unknown>) {
  if (sockets.size === 0) return;
  const text = JSON.stringify(payload);
  for (const ws of sockets) {
    try {
      ws.send(text);
    } catch {
      sockets.delete(ws);
    }
  }
}

function broadcastJobNow() {
  if (broadcastTimer) {
    clearTimeout(broadcastTimer);
    broadcastTimer = null;
  }
  broadcast({ type: "job", job, queue });
}

/** Coalesces rapid log lines into at most ~6 pushes/sec while keeping stage/scene changes immediate. */
function scheduleJobBroadcast() {
  if (broadcastTimer || sockets.size === 0) return;
  broadcastTimer = setTimeout(() => {
    broadcastTimer = null;
    broadcast({ type: "job", job, queue });
  }, 150);
}

const jobTitle = (req: RenderRequest) =>
  req.source === "preset" ? req.preset.replace(/_/g, " ") : req.source === "custom" ? (req.script?.title || "Custom short") : req.topic;

async function pump(stream: ReadableStream<Uint8Array>, onLine: (line: string) => void) {
  const decoder = new TextDecoder();
  let rest = "";
  for await (const chunk of stream) {
    const lines = (rest + decoder.decode(chunk, { stream: true })).split(/\r?\n|\r/);
    rest = lines.pop()!;
    lines.forEach(onLine);
  }
  if (rest) onLine(rest);
}

function resolveUpload(file: string | null | undefined): string | undefined {
  if (!file) return undefined;
  if (!uploadName.safeParse(file).success) return undefined;
  const full = join(UPLOADS, file);
  return existsSync(full) ? full : undefined;
}

function hydrateScriptMedia(script: DraftScript): DraftScript {
  return {
    ...script,
    scenes: script.scenes.map((sc) => {
      if (!sc.media_path) return sc;
      // Uploaded keys stored under output/.uploads/ are resolved to real paths; existing absolute paths pass through.
      const resolved = resolveUpload(sc.media_path);
      return resolved ? { ...sc, media_path: resolved } : sc;
    }),
  };
}

async function launch(request: RenderRequest) {
  await mkdir(OUTPUT, { recursive: true });
  await mkdir(PROJECTS, { recursive: true });
  const video = outputName(request);
  const projKey = request.projectName && projectNameSchema.safeParse(request.projectName).success
    ? request.projectName
    : video.replace(/\.mp4$/, "");
  const projectDir = join(PROJECTS, projKey);
  await mkdir(projectDir, { recursive: true });

  let scriptJsonPath: string | undefined;
  if (request.script) {
    scriptJsonPath = join(projectDir, "draft_script.json");
    await Bun.write(scriptJsonPath, JSON.stringify(hydrateScriptMedia(request.script), null, 2));
  }

  const musicFilePath = resolveUpload(request.customMusicFile);
  const voiceoverPath = resolveUpload(request.customVoiceoverFile);

  const mine: Job = {
    id: crypto.randomUUID(),
    state: "running",
    title: jobTitle(request),
    request,
    startedAt: Date.now(),
    finishedAt: null,
    progress: START,
    log: [],
    video,
    error: null,
  };
  const args = buildArgs(request, join("output", video), { scriptJsonPath, projectDir, musicFilePath, voiceoverPath });
  const proc = Bun.spawn([cfg.python, ...args], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
  job = mine;
  running = proc;
  broadcastJobNow();
  const onLine = (raw: string) => {
    const line = raw.replace(/\x1b\[[0-9;]*m/g, "").trimEnd();
    if (!line.trim()) return;
    mine.log.push(line);
    if (mine.log.length > 400) mine.log.shift();
    const prev = mine.progress;
    mine.progress = parseLine(line, prev, request.stage ?? "all");
    if (
      mine.progress.stage !== prev.stage ||
      mine.progress.scene !== prev.scene ||
      mine.progress.percent !== prev.percent ||
      mine.progress.detail !== prev.detail
    ) {
      broadcastJobNow();
    } else {
      scheduleJobBroadcast();
    }
  };
  void Promise.all([pump(proc.stdout, onLine), pump(proc.stderr, onLine), proc.exited]).then(async ([, , code]) => {
    if (running === proc) running = null;
    mine.finishedAt = Date.now();
    const partialStage = request.stage === "voice" || request.stage === "visuals";
    if (mine.state !== "cancelled") {
      if (code === 0 && (partialStage || existsSync(join(OUTPUT, video)))) {
        mine.state = "done";
        mine.progress = { ...mine.progress, percent: 100, detail: "Ready" };
      } else {
        mine.state = "failed";
        mine.error = failureReason(mine.log);
      }
    }
    broadcastJobNow();
    if (mine.state === "done") {
      broadcast({ type: "project_assets", projectName: projKey });
      if (!partialStage) broadcast({ type: "videos" });
    }
    // Start next queued render automatically.
    const next = queue.shift();
    if (next) void launch(next.request);
  });
  return mine;
}

async function startOrQueue(request: RenderRequest) {
  if (job?.state === "running") {
    const item: QueuedJob = { id: crypto.randomUUID(), title: jobTitle(request), request, queuedAt: Date.now() };
    queue.push(item);
    broadcastJobNow();
    return { job, queue, queued: true };
  }
  const active = await launch(request);
  return { job: active, queue, queued: false };
}

async function stopTree(pid: number) {
  const family = [pid];
  for (const parent of family) {
    const kids = await Bun.$`pgrep -P ${parent}`.nothrow().quiet().text();
    family.push(...kids.split("\n").filter(Boolean).map(Number));
  }
  for (const member of family) {
    try {
      process.kill(member, "SIGTERM");
    } catch {}
  }
}

async function cancel() {
  if (job?.state !== "running" || !running) throw fail(409, "Nothing is being made right now.");
  job.state = "cancelled";
  broadcastJobNow();
  await stopTree(running.pid);
  return job;
}

for (const signal of ["SIGINT", "SIGTERM"] as const)
  process.on(signal, async () => {
    if (running) await stopTree(running.pid);
    process.exit(0);
  });

async function renderPlan(req: RenderRequest) {
  const scriptPath = join(tmpdir(), `faceless-plan-${crypto.randomUUID()}.json`);
  if (req.script) await Bun.write(scriptPath, JSON.stringify(req.script, null, 2));
  const projectDir = req.projectName ? join(PROJECTS, req.projectName) : undefined;
  const args = [
    ...buildArgs(req, join(tmpdir(), "plan-unused.mp4"), {
      scriptJsonPath: req.script ? scriptPath : undefined,
      projectDir,
    }),
    "--plan-json",
  ];
  try {
    const proc = Bun.spawn([cfg.python, ...args], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
    const [stdout, stderr, code] = await Promise.all([new Response(proc.stdout).text(), new Response(proc.stderr).text(), proc.exited]);
    if (code !== 0) throw fail(400, lastLine(stderr) || "Could not compute render plan.");
    return JSON.parse(stdout);
  } finally {
    await rm(scriptPath, { force: true });
  }
}

async function runPythonJson<T>(args: string[], errFallback: string): Promise<T> {
  const proc = Bun.spawn([cfg.python, ...args], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
  const [stdout, stderr, code] = await Promise.all([new Response(proc.stdout).text(), new Response(proc.stderr).text(), proc.exited]);
  if (code !== 0) throw fail(400, lastLine(stderr) || errFallback);
  return JSON.parse(stdout) as T;
}

async function runTrackedPythonJson<T>(command: string, label: string, args: string[], errFallback: string): Promise<T> {
  const task: ModelTask = {
    id: crypto.randomUUID(),
    command,
    label,
    state: "running",
    startedAt: Date.now(),
    finishedAt: null,
    log: [`$ python ${args.map((a) => (a.length > 90 ? a.slice(0, 90) + "…" : a)).join(" ")}`],
    error: null,
  };
  currentModelTask = task;
  broadcastModelTaskNow();

  const proc = Bun.spawn([cfg.python, ...args], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
  const stderrChunks: string[] = [];
  const pumpStderr = (async () => {
    const reader = proc.stderr.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      stderrChunks.push(chunk);
      buf += chunk;
      const lines = buf.split(/\r?\n/);
      buf = lines.pop() ?? "";
      for (const rawLine of lines) {
        const ln = rawLine.trimEnd();
        if (!ln) continue;
        task.log.push(ln);
        if (task.log.length > 400) task.log.splice(0, task.log.length - 400);
      }
      scheduleModelTaskBroadcast();
    }
    const tail = (buf + decoder.decode()).trim();
    if (tail) {
      task.log.push(tail);
      if (task.log.length > 400) task.log.splice(0, task.log.length - 400);
    }
  })();

  const [stdout, code] = await Promise.all([new Response(proc.stdout).text(), proc.exited, pumpStderr]).then(
    ([out, exitCode]) => [out, exitCode] as const,
  );
  const stderr = stderrChunks.join("");
  if (code !== 0) {
    const msg = lastLine(stderr) || errFallback;
    task.state = "failed";
    task.finishedAt = Date.now();
    task.error = msg;
    broadcastModelTaskNow();
    throw fail(400, msg);
  }
  task.state = "done";
  task.finishedAt = Date.now();
  task.log.push("[done] Completed successfully.");
  broadcastModelTaskNow();
  return JSON.parse(stdout) as T;
}

// ------------------------------------------------------------------ draft script + voice preview + uploads
async function draftScript(req: ScriptRequest) {
  const args = [
    "-m",
    "faceless_shorts",
    "script",
    req.source === "preset" ? `--niche=${req.preset}` : `--topic=${req.topic}`,
    `--language=${req.language}`,
    "--script-engine=agy",
    ...(req.sceneCount ? [`--scenes=${req.sceneCount}`] : []),
    ...(req.tone ? [`--tone=${req.tone}`] : []),
    ...(req.flow ? [`--flow=${req.flow}`] : []),
    ...(req.stickman || req.flow === "stickman" ? ["--stickman"] : []),
    ...(req.dialogue ? ["--dialogue"] : []),
    ...(req.featuring?.length ? [`--featuring=${req.featuring.join(",")}`] : []),
    "--json",
  ];
  return runTrackedPythonJson<DraftScript>(
    "script",
    `Generate Storyboard via agy CLI`,
    args,
    "Could not draft the script.",
  );
}

async function reviseScript(req: ReviseScriptRequest) {
  const tmpPath = join(tmpdir(), `faceless-revise-${crypto.randomUUID()}.json`);
  await Bun.write(tmpPath, JSON.stringify(req.script, null, 2));
  try {
    const args = [
      "-m",
      "faceless_shorts",
      "revise",
      `--script-json=${tmpPath}`,
      `--feedback=${req.feedback}`,
      `--language=${req.language}`,
      "--script-engine=agy",
      ...(req.flow ? [`--flow=${req.flow}`] : []),
      ...(req.stickman || req.flow === "stickman" ? ["--stickman"] : []),
      ...(req.dialogue ? ["--dialogue"] : []),
      ...(req.featuring?.length ? [`--featuring=${req.featuring.join(",")}`] : []),
      "--json",
    ];
    return await runTrackedPythonJson<DraftScript>(
      "revise",
      `Revise Storyboard via agy CLI`,
      args,
      "Could not revise the storyboard.",
    );
  } finally {
    await rm(tmpPath, { force: true });
  }
}

async function voicePreview(url: URL) {
  const engine = url.searchParams.get("engine") || "edge";
  const voice = url.searchParams.get("voice") || "christopher";
  const language = url.searchParams.get("language") || "en";
  const rate = url.searchParams.get("rate") || "+0%";
  const voiceStyle = url.searchParams.get("voiceStyle") || "";
  if (!/^[\w-]{1,40}$/.test(engine) || !/^[\w-]{1,40}$/.test(voice) || !/^[\w-]{1,12}$/.test(language)) {
    throw fail(400, "Invalid voice preview parameters.");
  }
  await mkdir(PREVIEWS, { recursive: true });
  const ext = engine === "gemini" ? ".wav" : ".mp3";
  const hash = createHash("sha1").update([engine, voice, language, rate, voiceStyle].join("|")).digest("hex").slice(0, 16);
  const outPath = join(PREVIEWS, `${engine}-${voice}-${hash}${ext}`);
  if (!existsSync(outPath)) {
    const args = [
      "-m",
      "faceless_shorts",
      "voice-preview",
      `--tts-engine=${engine}`,
      `--voice=${voice}`,
      `--language=${language}`,
      `--rate=${rate}`,
      ...(voiceStyle ? [`--voice-style=${voiceStyle}`] : []),
      `--output=${outPath}`,
    ];
    const proc = Bun.spawn([cfg.python, ...args], { cwd: REPO, env: pythonEnv(), stdout: "pipe", stderr: "pipe" });
    const [stderr, code] = await Promise.all([new Response(proc.stderr).text(), proc.exited]);
    if (code !== 0 || !existsSync(outPath)) throw fail(400, lastLine(stderr) || "Could not generate voice preview.");
  }
  return new Response(Bun.file(outPath), { headers: { "cache-control": "private, max-age=86400" } });
}

const UPLOAD_EXTS: Record<string, string> = {
  "audio/mpeg": ".mp3",
  "audio/mp3": ".mp3",
  "audio/wav": ".wav",
  "audio/x-wav": ".wav",
  "audio/mp4": ".m4a",
  "audio/x-m4a": ".m4a",
  "audio/ogg": ".ogg",
  "image/jpeg": ".jpg",
  "image/png": ".png",
  "image/webp": ".webp",
  "video/mp4": ".mp4",
  "video/quicktime": ".mov",
  "video/webm": ".webm",
};
const ALLOWED_UPLOAD_EXT_SET = new Set(Object.values(UPLOAD_EXTS));
const MAX_UPLOAD_BYTES = 100_000_000;

async function handleUpload(req: Req) {
  const form = await req.formData().catch(() => null);
  const file = form?.get("file");
  if (!(file instanceof File) || file.size === 0) throw fail(400, "Choose a file to upload.");
  if (file.size > MAX_UPLOAD_BYTES) throw fail(400, "File is larger than 100 MB.");
  const extFromType = UPLOAD_EXTS[file.type];
  const extFromName = extname(file.name || "").toLowerCase();
  const ext = extFromType || (ALLOWED_UPLOAD_EXT_SET.has(extFromName) ? extFromName : "");
  if (!ext) throw fail(400, "Unsupported file type. Use MP3/WAV/M4A for audio, JPG/PNG/WebP for images, or MP4/MOV/WebM for video clips.");
  await mkdir(UPLOADS, { recursive: true });
  const stored = `${crypto.randomUUID()}${ext}`;
  await Bun.write(join(UPLOADS, stored), file);
  return { file: stored, name: file.name || stored };
}

async function attachClipToScene(sbId: string, sceneIndex1Based: number, storedFile: string) {
  const sb = storyboards.get(sbId);
  if (!sb) throw fail(404, "That storyboard no longer exists.");
  if (!Number.isInteger(sceneIndex1Based) || sceneIndex1Based < 1 || sceneIndex1Based > sb.script.scenes.length) {
    throw fail(400, `Scene index must be between 1 and ${sb.script.scenes.length}.`);
  }
  const nextScript: DraftScript = {
    ...sb.script,
    scenes: sb.script.scenes.map((sc, i) => (i === sceneIndex1Based - 1 ? { ...sc, media_path: storedFile } : sc)),
  };
  const updated = storyboards.update(sbId, { script: nextScript });
  if (!updated) throw fail(404, "That storyboard no longer exists.");
  broadcast({ type: "storyboards" });
  return updated;
}

async function handleSceneClipUpload(req: Req, sbId: string, sceneIndex1Based: number) {
  const ct = (req.headers.get("content-type") || "").toLowerCase();
  let stored: string;
  let originalName: string;
  if (ct.includes("multipart/form-data")) {
    const uploaded = await handleUpload(req);
    stored = uploaded.file;
    originalName = uploaded.name;
  } else {
    const rawBuf = await req.arrayBuffer();
    if (rawBuf.byteLength === 0) throw fail(400, "Empty clip upload.");
    if (rawBuf.byteLength > MAX_UPLOAD_BYTES) throw fail(400, "File is larger than 100 MB.");
    const rawName = req.headers.get("x-filename") || "";
    const mime = ct.split(";")[0]?.trim() || "";
    const extFromType = UPLOAD_EXTS[mime];
    const extFromName = extname(rawName).toLowerCase();
    const ext = extFromType || (WATCHABLE_CLIP_EXTS.has(extFromName) ? extFromName : ".mp4");
    await mkdir(UPLOADS, { recursive: true });
    stored = `${crypto.randomUUID()}${ext}`;
    originalName = rawName || stored;
    await Bun.write(join(UPLOADS, stored), new Uint8Array(rawBuf));
  }
  const storyboard = await attachClipToScene(sbId, sceneIndex1Based, stored);
  return { storyboard, sceneIndex: sceneIndex1Based, file: stored, name: originalName };
}

const clipWatcher = new ClipInboxWatcher(
  async (sbId, fullPath, fileName) => {
    const sb = storyboards.get(sbId);
    if (!sb) return null;
    const projName = `sb-${sb.id.slice(0, 12)}`;
    const projDir = join(PROJECTS, projName);
    const nextIdx = sb.script.scenes.findIndex((sc, i) => {
      if (sc.media_path) return false;
      const num = String(i + 1).padStart(2, "0");
      return !existsSync(join(projDir, `clip_scene_${num}.mp4`));
    });
    if (nextIdx < 0) return null;

    const ext = extname(fileName).toLowerCase();
    if (!WATCHABLE_CLIP_EXTS.has(ext)) return null;
    await mkdir(UPLOADS, { recursive: true });
    const stored = `${crypto.randomUUID()}${ext}`;
    await copyFile(fullPath, join(UPLOADS, stored));
    await attachClipToScene(sbId, nextIdx + 1, stored);
    return {
      fileName,
      sceneIndex: nextIdx + 1,
      uploadedAs: stored,
      importedAt: Date.now(),
    };
  },
  (status) => {
    broadcast({ type: "watcher", status });
  },
);

// ------------------------------------------------------------------ videos
async function videos() {
  const names = existsSync(OUTPUT) ? (await readdir(OUTPUT)).filter((n) => videoName.safeParse(n).success) : [];
  const rows = await Promise.all(
    names.map(async (name) => {
      const info = await stat(join(OUTPUT, name));
      const meta = await Bun.file(join(OUTPUT, name.replace(/\.mp4$/, "_metadata.json"))).json().catch(() => null);
      const projPath = join(OUTPUT, name.replace(/\.mp4$/, "_project.json"));
      const hasProject = existsSync(projPath);
      const proj = hasProject ? await Bun.file(projPath).json().catch(() => null) : null;
      const rawSettings = proj && typeof proj.settings === "object" && proj.settings ? (proj.settings as Record<string, unknown>) : null;
      const config = rawSettings
        ? {
            videoEngine: typeof rawSettings.videoEngine === "string" ? rawSettings.videoEngine : undefined,
            imageEngine: typeof rawSettings.imageEngine === "string" ? rawSettings.imageEngine : undefined,
            ttsEngine: typeof rawSettings.ttsEngine === "string" ? rawSettings.ttsEngine : undefined,
            scriptEngine: typeof rawSettings.scriptEngine === "string" ? rawSettings.scriptEngine : undefined,
            scriptModel: typeof rawSettings.scriptModel === "string" && rawSettings.scriptModel ? rawSettings.scriptModel : undefined,
            language: typeof rawSettings.language === "string" ? rawSettings.language : undefined,
            voice: typeof rawSettings.voice === "string" ? rawSettings.voice : undefined,
            speechMode: typeof rawSettings.speechMode === "string" ? rawSettings.speechMode : undefined,
            useVideoAudio: typeof rawSettings.useVideoAudio === "boolean" ? rawSettings.useVideoAudio : undefined,
            artStyle: typeof rawSettings.artStyle === "string" ? rawSettings.artStyle : undefined,
            transition: typeof rawSettings.transition === "string" ? rawSettings.transition : undefined,
            quality: typeof rawSettings.quality === "string" ? rawSettings.quality : undefined,
            effects: typeof rawSettings.effects === "string" ? rawSettings.effects : undefined,
            music: typeof rawSettings.music === "string" ? rawSettings.music : undefined,
            subtitlesEnabled: typeof rawSettings.subtitlesEnabled === "boolean" ? rawSettings.subtitlesEnabled : undefined,
            subtitleStyle: typeof rawSettings.subtitleStyle === "string" ? rawSettings.subtitleStyle : undefined,
            featuring: Array.isArray(rawSettings.featuring) ? (rawSettings.featuring as string[]) : undefined,
            sceneCount:
              typeof rawSettings.sceneCount === "number"
                ? rawSettings.sceneCount
                : Array.isArray(proj?.script?.scenes)
                  ? proj.script.scenes.length
                  : undefined,
          }
        : null;
      return {
        name,
        size: info.size,
        createdAt: Math.round(info.mtimeMs / 1000),
        title: (meta?.youtube?.title as string | undefined) ?? null,
        caption: (meta?.tiktok?.caption as string | undefined) ?? null,
        tags: (meta?.youtube?.tags as string[] | undefined) ?? [],
        hasProject,
        config,
      };
    }),
  );
  const unfinished = job?.state === "running" ? job.video : null;
  return rows.filter((v) => v.size > 0 && v.name !== unfinished).sort((a, b) => b.createdAt - a.createdAt);
}

async function videoProject(name: string | undefined) {
  const path = videoPath(name);
  const projPath = path.replace(/\.mp4$/, "_project.json");
  if (!existsSync(projPath)) throw fail(404, "No editable project was saved for this short.");
  const data = await Bun.file(projPath).json();
  const projDir = typeof data.project_dir === "string" ? data.project_dir : "";
  const projName = projDir && projDir.startsWith(PROJECTS) ? basename(projDir) : null;
  return { ...data, projectName: projName };
}

const PROJECT_ASSET_FILE = /^(master_voice\.(mp3|wav|m4a|ogg)|master_dialogue\.wav|image_scene_\d{2}\.jpg|styled_scene_\d{2}\.jpg|clip_scene_\d{2}\.mp4)$/;
const CLONABLE_VISUAL_FILE = /^(visual_manifest\.json|image_scene_\d{2}\.jpg|styled_scene_\d{2}\.jpg|clip_scene_\d{2}\.mp4)$/;
const CLONABLE_AUDIO_FILE = /^(master_voice\.(mp3|wav|m4a|ogg)|master_dialogue\.wav|voice_meta\.json)$/;

/** Clone selected reusable visual & audio assets from a parent/source project into a new variant's project folder. */
async function cloneProjectAssets(
  sourceProject: string | null | undefined,
  targetProject: string,
  opts: { visuals?: boolean; audio?: boolean } = {},
) {
  const carryVisuals = opts.visuals !== false;
  const carryAudio = opts.audio !== false;
  if (!carryVisuals && !carryAudio) return;
  if (!sourceProject || sourceProject === targetProject) return;
  const srcCheck = projectNameSchema.safeParse(sourceProject);
  const dstCheck = projectNameSchema.safeParse(targetProject);
  if (!srcCheck.success || !dstCheck.success) return;
  const srcDir = join(PROJECTS, srcCheck.data);
  if (!existsSync(srcDir)) return;
  const dstDir = join(PROJECTS, dstCheck.data);
  await mkdir(dstDir, { recursive: true });
  const files = await readdir(srcDir);
  await Promise.all(
    files
      .filter((f) => (carryVisuals && CLONABLE_VISUAL_FILE.test(f)) || (carryAudio && CLONABLE_AUDIO_FILE.test(f)))
      .map((f) => copyFile(join(srcDir, f), join(dstDir, f)).catch(() => {})),
  );
}

async function projectAssets(name: string | undefined) {
  const parsed = projectNameSchema.safeParse(name);
  if (!parsed.success) throw fail(400, "Invalid project name.");
  const dir = join(PROJECTS, parsed.data);
  if (!existsSync(dir)) return { projectName: parsed.data, voice: null, scenes: [] };

  let voice: { durationSec: number; sceneDurations: number[]; url: string; updatedAt: number } | null = null;
  const voiceMetaPath = join(dir, "voice_meta.json");
  if (existsSync(voiceMetaPath)) {
    try {
      const meta = await Bun.file(voiceMetaPath).json();
      const audioName = String(meta.audio_path || "");
      const audioPath = join(dir, audioName);
      if (PROJECT_ASSET_FILE.test(audioName) && existsSync(audioPath)) {
        const st = await stat(audioPath);
        const sceneDurations = Array.isArray(meta.scene_timings)
          ? (meta.scene_timings as number[][]).map((t) => Number(t?.[2] ?? 0))
          : [];
        voice = {
          durationSec: Number(meta.duration_sec || 0),
          sceneDurations,
          url: `/api/projects/${encodeURIComponent(parsed.data)}/file/${encodeURIComponent(audioName)}?v=${Math.round(st.mtimeMs)}`,
          updatedAt: Math.round(st.mtimeMs),
        };
      }
    } catch {}
  }

  const files = await readdir(dir);
  const indices = new Set<number>();
  for (const f of files) {
    const m = f.match(/^(?:image|styled|clip)_scene_(\d{2})\.(?:jpg|mp4)$/);
    if (m) indices.add(Number(m[1]));
  }
  const scenes = await Promise.all(
    [...indices]
      .sort((a, b) => a - b)
      .map(async (index) => {
        const pad = String(index).padStart(2, "0");
        const styledName = `styled_scene_${pad}.jpg`;
        const rawName = `image_scene_${pad}.jpg`;
        const clipName = `clip_scene_${pad}.mp4`;
        const imgName = existsSync(join(dir, styledName)) ? styledName : existsSync(join(dir, rawName)) ? rawName : null;
        const hasClip = existsSync(join(dir, clipName));
        const imgStat = imgName ? await stat(join(dir, imgName)) : null;
        const clipStat = hasClip ? await stat(join(dir, clipName)) : null;
        return {
          index,
          imageUrl: imgName && imgStat ? `/api/projects/${encodeURIComponent(parsed.data)}/file/${imgName}?v=${Math.round(imgStat.mtimeMs)}` : null,
          clipUrl: hasClip && clipStat ? `/api/projects/${encodeURIComponent(parsed.data)}/file/${clipName}?v=${Math.round(clipStat.mtimeMs)}` : null,
        };
      }),
  );
  return { projectName: parsed.data, voice, scenes };
}

function projectAssetPath(name: string | undefined, file: string | undefined) {
  const p = projectNameSchema.safeParse(name);
  if (!p.success || !file || !PROJECT_ASSET_FILE.test(file)) throw fail(400, "Invalid project asset.");
  const full = join(PROJECTS, p.data, file);
  if (!existsSync(full)) throw fail(404, "Asset not generated yet.");
  return full;
}

async function poster(name: string | undefined) {
  const video = videoPath(name);
  const image = join(OUTPUT, ".posters", name!.replace(/\.mp4$/, ".jpg"));
  if (!existsSync(image)) {
    await mkdir(dirname(image), { recursive: true });
    const made = Bun.spawn(["ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", video, "-frames:v", "1", "-vf", "scale=360:-2", image], { stdout: "ignore", stderr: "ignore" });
    if ((await made.exited) !== 0 || !existsSync(image)) throw fail(500, "Could not make a picture of this short.");
  }
  return image;
}

function videoPath(name: string | undefined) {
  const parsed = videoName.safeParse(name);
  if (!parsed.success) throw fail(400, "That is not a video name.");
  const path = join(OUTPUT, parsed.data);
  if (!existsSync(path)) throw fail(404, "That short is no longer there.");
  return path;
}

// ------------------------------------------------------------- your models
type MyModel = {
  id: string;
  name: string;
  kind: string;
  description: string;
  style?: string;
  personality?: string;
  defaultVoice?: string;
  source?: string;
  created: number;
  updated?: number;
};
let modelsFolder: string | null = null;
const PHOTO_TYPES: Record<string, string> = { "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp" };
const MAX_PHOTO = 20_000_000;

type ModelTask = {
  id: string;
  command: string;
  label: string;
  state: "running" | "done" | "failed";
  startedAt: number;
  finishedAt: number | null;
  log: string[];
  error: string | null;
};

let currentModelTask: ModelTask | null = null;
let modelTaskBroadcastTimer: ReturnType<typeof setTimeout> | null = null;

function broadcastModelTaskNow() {
  if (modelTaskBroadcastTimer) {
    clearTimeout(modelTaskBroadcastTimer);
    modelTaskBroadcastTimer = null;
  }
  broadcast({ type: "model_task", task: currentModelTask });
}

function scheduleModelTaskBroadcast() {
  if (modelTaskBroadcastTimer) return;
  modelTaskBroadcastTimer = setTimeout(() => {
    modelTaskBroadcastTimer = null;
    broadcast({ type: "model_task", task: currentModelTask });
  }, 100);
}

function describeModelCommand(args: string[]): string {
  const cmd = args[0] || "models";
  const target = args[1] && !args[1].startsWith("--") ? ` (${args[1]})` : "";
  switch (cmd) {
    case "generate":
      return "Generate AI Model Portrait via agy CLI";
    case "add":
      return "Add Model & Auto-Describe via agy CLI";
    case "edit":
      return args.some((a) => a.startsWith("--edit-prompt=") || a === "--regenerate")
        ? `Refine Model Portrait via agy CLI${target}`
        : `Update Model${target}`;
    default:
      return `Model task: ${cmd}${target}`;
  }
}

async function myModels(args: string[] = ["list"]) {
  const cmdName = args[0] || "list";
  const trackLive = cmdName !== "list";
  let task: ModelTask | null = null;
  if (trackLive) {
    task = {
      id: crypto.randomUUID(),
      command: cmdName,
      label: describeModelCommand(args),
      state: "running",
      startedAt: Date.now(),
      finishedAt: null,
      log: [`$ python -m faceless_shorts models ${args.map((a) => (a.length > 80 ? a.slice(0, 80) + "…" : a)).join(" ")}`],
      error: null,
    };
    currentModelTask = task;
    broadcastModelTaskNow();
  }

  const proc = Bun.spawn([cfg.python, "-m", "faceless_shorts", "models", ...args, "--json"], {
    cwd: REPO,
    env: pythonEnv(),
    stdout: "pipe",
    stderr: "pipe",
  });

  const stderrChunks: string[] = [];
  const pumpStderr = (async () => {
    const reader = proc.stderr.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      stderrChunks.push(chunk);
      if (task) {
        buf += chunk;
        const lines = buf.split(/\r?\n/);
        buf = lines.pop() ?? "";
        for (const rawLine of lines) {
          const ln = rawLine.trimEnd();
          if (!ln) continue;
          task.log.push(ln);
          if (task.log.length > 400) task.log.splice(0, task.log.length - 400);
        }
        scheduleModelTaskBroadcast();
      }
    }
    const tail = (buf + decoder.decode()).trim();
    if (tail && task) {
      task.log.push(tail);
      if (task.log.length > 400) task.log.splice(0, task.log.length - 400);
    }
  })();

  const [stdout, code] = await Promise.all([new Response(proc.stdout).text(), proc.exited, pumpStderr]).then(
    ([out, exitCode]) => [out, exitCode] as const,
  );
  const stderr = stderrChunks.join("");

  if (code !== 0) {
    const msg = lastLine(stderr) || "The model could not be saved.";
    if (task) {
      task.state = "failed";
      task.finishedAt = Date.now();
      task.error = msg;
      broadcastModelTaskNow();
    }
    throw fail(400, msg);
  }

  if (task) {
    task.state = "done";
    task.finishedAt = Date.now();
    task.log.push("[done] Completed successfully.");
    broadcastModelTaskNow();
  }

  const answer = JSON.parse(stdout) as { folder: string; models: MyModel[]; changed?: MyModel };
  if (answer.folder) modelsFolder = answer.folder;
  return answer;
}

const fieldArgs = (f: { name: string; kind: string; description: string; style?: string; personality?: string; defaultVoice?: string }) => [
  `--name=${f.name}`,
  `--kind=${f.kind}`,
  `--description=${f.description}`,
  `--style=${f.style ?? ""}`,
  `--personality=${f.personality ?? ""}`,
  `--voice=${f.defaultVoice ?? ""}`,
];

async function readPhotoUpload(form: FormData | null) {
  const photo = form?.get("photo");
  if (!(photo instanceof File) || photo.size === 0) throw fail(400, "Choose a photo.");
  const ext = PHOTO_TYPES[photo.type];
  if (!ext) throw fail(400, "Use a JPEG, PNG or WebP photo. (An iPhone HEIC photo: share it as JPEG, or take a screenshot of it.)");
  if (photo.size > MAX_PHOTO) throw fail(400, `The photo is larger than ${MAX_PHOTO / 1e6} MB. Use a smaller one.`);
  const upload = join(tmpdir(), `faceless-model-${crypto.randomUUID()}${ext}`);
  await Bun.write(upload, photo);
  return upload;
}

const formModelFields = (form: FormData) =>
  anyModelFields.safeParse({
    name: form.get("name"),
    kind: form.get("kind"),
    description: form.get("description") ?? "",
    style: form.get("style") ?? "",
    personality: form.get("personality") ?? "",
    defaultVoice: form.get("defaultVoice") ?? "",
  });

async function addModel(req: Req) {
  const form = await req.formData().catch(() => null);
  const upload = await readPhotoUpload(form);
  const fields = formModelFields(form!);
  if (!fields.success) {
    await rm(upload, { force: true });
    throw fail(400, fields.error.issues[0]?.message ?? "bad request");
  }
  try {
    return await myModels(["add", ...fieldArgs(fields.data), `--image=${upload}`]);
  } finally {
    await rm(upload, { force: true });
  }
}

async function editModel(req: Req) {
  const id = modelParam(req);
  const contentType = req.headers.get("content-type") ?? "";
  if (contentType.includes("multipart/form-data")) {
    const form = await req.formData().catch(() => null);
    const upload = await readPhotoUpload(form);
    const fields = formModelFields(form!);
    if (!fields.success) {
      await rm(upload, { force: true });
      throw fail(400, fields.error.issues[0]?.message ?? "bad request");
    }
    try {
      return await myModels(["edit", id, ...fieldArgs(fields.data), `--image=${upload}`]);
    } finally {
      await rm(upload, { force: true });
    }
  }
  const payload = await body(req, editModelSchema);
  const extra = [
    ...(payload.regenerate ? ["--regenerate"] : []),
    ...(payload.editPrompt ? [`--edit-prompt=${payload.editPrompt}`] : []),
  ];
  return await myModels(["edit", id, ...fieldArgs(payload), ...extra]);
}

function modelParam(req: Req) {
  const id = modelId.safeParse(req.params.id);
  if (!id.success) throw fail(400, "That is not a model.");
  return id.data;
}

async function modelPhoto(id: string) {
  if (!modelsFolder) await myModels();
  const path = join(modelsFolder!, id, "photo.jpg");
  if (!existsSync(path)) throw fail(404, "That model is no longer there.");
  return path;
}

// ------------------------------------------------------------------ server
type Req = Bun.BunRequest<any>;
const api = (handler: (req: Req) => Response | Promise<Response>) => async (req: Req) => {
  if (!allowed(req, cfg.allowedHosts)) return json({ error: "forbidden" }, 403);
  try {
    return await handler(req);
  } catch (e) {
    return json({ error: e instanceof Error ? e.message : String(e) }, (e as { status?: number }).status ?? 500);
  }
};
const body = async <T>(req: Req, schema: { safeParse: (v: unknown) => { success: true; data: T } | { success: false; error: { issues: { path?: PropertyKey[]; message: string }[] } } }) => {
  const parsed = schema.safeParse(await req.json().catch(() => null));
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const where = issue?.path?.length ? `${issue.path.join(".")}: ` : "";
    throw fail(400, `${where}${issue?.message ?? "bad request"}`);
  }
  return parsed.data;
};

if (await fetch(`http://${cfg.host}:${cfg.port}/api/job`, { signal: AbortSignal.timeout(1000) }).then(() => true, () => false)) {
  console.error(`Something already answers on port ${cfg.port}, probably another copy of this app. Stop it first, or set another "port" in ui/config.json.`);
  process.exit(1);
}

const server = Bun.serve({
  hostname: cfg.host,
  port: cfg.port,
  development: process.argv.includes("--dev"),
  routes: {
    "/": app,
    "/studio": app,
    "/studio/:step": app,
    "/storyboards": app,
    "/models": app,
    "/models/:id": app,
    "/exports": app,
    "/exports/:video": app,
    "/icon.png": () => new Response(Bun.file(join(import.meta.dir, "web/icon.png"))),
    "/api/options": {
      GET: api(async () => {
        const all = await options();
        return json({ ...all, settings: {} });
      }),
    },
    "/api/settings": {
      PUT: api(async (req) => {
        const { geminiKey, heygenKey, downloadsFolder } = await body(req, settingsSchema);
        const keyArgs: string[] = [];
        const stdinLines: string[] = [];
        if (geminiKey !== undefined) {
          keyArgs.push("--gemini-key=-");
          stdinLines.push(geminiKey);
        }
        if (heygenKey !== undefined) {
          keyArgs.push("--heygen-key=-");
          stdinLines.push(heygenKey);
        }
        if (downloadsFolder !== undefined) {
          keyArgs.push(`--downloads-folder=${downloadsFolder}`);
        }
        const proc = Bun.spawn([cfg.python, "-m", "faceless_shorts", "config", ...keyArgs], {
          cwd: REPO,
          env: pythonEnv(),
          stdin: stdinLines.length === 0 ? "ignore" : new Blob([stdinLines.join("\n") + "\n"]),
          stdout: "ignore",
          stderr: "pipe",
        });
        const [stderr, code] = await Promise.all([new Response(proc.stderr).text(), proc.exited]);
        if (code !== 0) throw fail(400, lastLine(stderr) || "The settings could not be saved.");
        choices = null;
        broadcast({ type: "options" });
        return json({});
      }),
    },
    "/api/script": {
      POST: api(async (req) => json({ script: await draftScript(await body(req, scriptRequestSchema)) })),
    },
    "/api/script/revise": {
      POST: api(async (req) => json({ script: await reviseScript(await body(req, reviseScriptSchema)) })),
    },
    "/api/script/analyze-assets": {
      POST: api(async (req) => {
        const raw = (await req.json()) as { script?: unknown };
        const scriptObj = raw?.script && typeof raw.script === "object" ? raw.script : raw;
        const res = await runPythonJson(
          [
            "-c",
            "import json, sys; from faceless_shorts import sketch_assets; print(json.dumps(sketch_assets.analyze_script_assets(json.loads(sys.argv[1]))))",
            JSON.stringify(scriptObj ?? {}),
          ],
          "Could not analyze script assets.",
        );
        return json(res);
      }),
    },
    "/api/plan": {
      POST: api(async (req) => json(await renderPlan(await body(req, renderRequest)))),
    },
    "/api/storyboards": {
      GET: api(() => json({ storyboards: storyboards.list() })),
      POST: api(async (req) => {
        const parsed = await body(req, createStoryboardSchema);
        const created = storyboards.create(parsed);
        const srcProj = parsed.sourceProject || (parsed.parentId ? `sb-${parsed.parentId.slice(0, 12)}` : null);
        if (srcProj) {
          await cloneProjectAssets(srcProj, `sb-${created.id.slice(0, 12)}`, {
            visuals: parsed.carryForward?.visuals ?? true,
            audio: parsed.carryForward?.audio ?? true,
          });
        }
        broadcast({ type: "storyboards" });
        return json({ storyboard: created, storyboards: storyboards.list() }, 201);
      }),
    },
    "/api/storyboards/:id": {
      GET: api((req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        const item = storyboards.get(id.data);
        if (!item) throw fail(404, "That storyboard no longer exists.");
        return json({ storyboard: item });
      }),
      PATCH: api(async (req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        const updated = storyboards.update(id.data, await body(req, updateStoryboardSchema));
        if (!updated) throw fail(404, "That storyboard no longer exists.");
        broadcast({ type: "storyboards" });
        return json({ storyboard: updated, storyboards: storyboards.list() });
      }),
      DELETE: api(async (req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        if (!storyboards.remove(id.data)) throw fail(404, "That storyboard no longer exists.");
        const projDir = join(PROJECTS, `sb-${id.data.slice(0, 12)}`);
        await rm(projDir, { recursive: true, force: true }).catch(() => {});
        broadcast({ type: "storyboards" });
        return json({ deleted: id.data, storyboards: storyboards.list() });
      }),
    },
    "/api/storyboards/:id/duplicate": {
      POST: api(async (req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        const payload = duplicateStoryboardSchema.safeParse(await req.json().catch(() => ({})));
        const copy = storyboards.duplicate(id.data, payload.success ? payload.data.variantLabel : undefined);
        if (!copy) throw fail(404, "That storyboard no longer exists.");
        await cloneProjectAssets(`sb-${id.data.slice(0, 12)}`, `sb-${copy.id.slice(0, 12)}`);
        broadcast({ type: "storyboards" });
        return json({ storyboard: copy, storyboards: storyboards.list() }, 201);
      }),
    },
    "/api/storyboards/:id/prompts": {
      GET: api(async (req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        const sb = storyboards.get(id.data);
        if (!sb) throw fail(404, "That storyboard no longer exists.");
        const projName = `sb-${sb.id.slice(0, 12)}`;
        const assets = await projectAssets(projName);
        const scenes = sb.script.scenes.map((sc, i) => {
          const durationSec = assets.voice?.sceneDurations?.[i] ?? sc.duration_estimate ?? null;
          const existingAsset = assets.scenes.find((a) => a.index === i + 1);
          const hasClip = Boolean(sc.media_path || existingAsset?.clipUrl);
          return {
            index: i + 1,
            speaker: sc.speaker || "Narrator",
            text: sc.text,
            visualPrompt: sc.visual_prompt,
            veoPrompt: buildStandaloneVeoPrompt(sb.script, sc, i, durationSec),
            durationSec,
            mediaPath: sc.media_path ?? null,
            hasClip,
          };
        });
        const nextMissingScene = scenes.find((sc) => !sc.hasClip)?.index ?? null;
        return json({
          storyboardId: sb.id,
          name: sb.name,
          variantLabel: sb.variantLabel,
          projectName: projName,
          visualStyle: sb.script.visual_style ?? "",
          nextMissingScene,
          scenes,
        });
      }),
    },
    "/api/storyboards/:id/scenes/:index/clip": {
      POST: api(async (req) => {
        const id = storyboardId.safeParse(req.params.id);
        if (!id.success) throw fail(400, "Invalid storyboard id.");
        const sceneNum = Number(req.params.index);
        return json(await handleSceneClipUpload(req, id.data, sceneNum), 201);
      }),
    },
    "/api/watcher": {
      GET: api(() => json(clipWatcher.status())),
    },
    "/api/watcher/start": {
      POST: api(async (req) => {
        const payload = await body(req, watcherStartSchema);
        if (!storyboards.get(payload.storyboardId)) throw fail(404, "Save the storyboard first before starting auto-import.");
        const status = await clipWatcher.start(payload.storyboardId, payload.folder);
        return json(status);
      }),
    },
    "/api/watcher/stop": {
      POST: api(() => json(clipWatcher.stop())),
    },
    "/api/voice-preview": {
      GET: api((req) => voicePreview(new URL(req.url))),
    },
    "/api/uploads": {
      POST: api(async (req) => json(await handleUpload(req))),
    },
    "/api/job": {
      GET: api(() => json({ job, queue })),
      POST: api(async (req) => json(await startOrQueue(await body(req, renderRequest)))),
      DELETE: api(async () => json({ job: await cancel(), queue })),
    },
    "/api/queue/:id": {
      DELETE: api((req) => {
        const idx = queue.findIndex((q) => q.id === req.params.id);
        if (idx === -1) throw fail(404, "That queued item is no longer in the queue.");
        queue.splice(idx, 1);
        broadcastJobNow();
        return json({ job, queue });
      }),
    },
    "/api/videos": { GET: api(async () => json({ videos: await videos() })) },
    "/api/models": {
      GET: api(async () => json(await myModels())),
      POST: api(async (req) => {
        const answer = await addModel(req);
        broadcast({ type: "models", data: answer });
        return json(answer);
      }),
    },
    "/api/models/generate": {
      POST: api(async (req) => {
        const fields = await body(req, anyModelFields);
        const answer = await myModels(["generate", ...fieldArgs(fields)]);
        broadcast({ type: "models", data: answer });
        return json(answer);
      }),
    },
    "/api/models/stickman": {
      POST: api(async (req) => {
        const raw = (await req.json()) as Record<string, unknown>;
        const payload = JSON.stringify({
          name: String(raw.name ?? ""),
          kind: String(raw.kind ?? "man"),
          description: String(raw.description ?? ""),
          personality: String(raw.personality ?? ""),
          default_voice: String(raw.defaultVoice ?? raw.default_voice ?? ""),
          stick: raw.stick && typeof raw.stick === "object" ? raw.stick : {},
        });
        await runPythonJson(
          [
            "-c",
            "import json, sys; from faceless_shorts import my_models; d=json.loads(sys.argv[1]); m=my_models.add_stickman(d['name'], d['kind'], description=d['description'], personality=d['personality'], default_voice=d['default_voice'], stick=d['stick']); print(json.dumps(m.to_json()))",
            payload,
          ],
          "Could not create stickman model.",
        );
        const answer = await myModels();
        broadcast({ type: "models", data: answer });
        return json(answer, 201);
      }),
    },
    "/api/models/:id/stick": {
      PUT: api(async (req) => {
        const id = modelParam(req);
        const raw = (await req.json()) as Record<string, unknown>;
        await runPythonJson(
          [
            "-c",
            "import json, sys; from faceless_shorts import my_models; m=my_models.edit(sys.argv[1], stick=json.loads(sys.argv[2])); print(json.dumps(m.to_json()))",
            id,
            JSON.stringify(raw),
          ],
          "Could not update stickman representation.",
        );
        const answer = await myModels();
        broadcast({ type: "models", data: answer });
        return json(answer);
      }),
    },
    "/api/models/:id": {
      PATCH: api(async (req) => {
        const answer = await editModel(req);
        broadcast({ type: "models", data: answer });
        return json(answer);
      }),
      DELETE: api(async (req) => {
        const answer = await myModels(["remove", modelParam(req)]);
        broadcast({ type: "models", data: answer });
        return json(answer);
      }),
    },
    "/api/models/task": {
      GET: api(() => json({ task: currentModelTask })),
      DELETE: api(() => {
        if (currentModelTask?.state !== "running") {
          currentModelTask = null;
          broadcastModelTaskNow();
        }
        return json({ task: currentModelTask });
      }),
    },
    "/api/models/:id/photo": { GET: api(async (req) => new Response(Bun.file(await modelPhoto(modelParam(req))), { headers: { "cache-control": "private, max-age=31536000, immutable" } })) },
    "/api/videos/:name": {
      DELETE: api(async (req) => {
        const path = videoPath(req.params.name);
        await rm(path);
        await rm(path.replace(/\.mp4$/, "_metadata.json"), { force: true });
        await rm(path.replace(/\.mp4$/, "_project.json"), { force: true });
        await rm(join(OUTPUT, ".posters", req.params.name!.replace(/\.mp4$/, ".jpg")), { force: true });
        broadcast({ type: "videos" });
        return json({ deleted: req.params.name });
      }),
    },
    "/api/stick-models": {
      GET: api(async () => {
        const res = await runPythonJson<{ stickModels: unknown[]; props: unknown[] }>(
          ["-c", "import json; from faceless_shorts import sketch_assets; print(json.dumps({'stickModels': [m.to_dict() for m in sketch_assets.list_stick_models()], 'props': sketch_assets.list_props()}))"],
          "Could not load stickman models and SVG props.",
        );
        return json(res);
      }),
      POST: api(async (req) => {
        const raw = (await req.json()) as Record<string, unknown>;
        const payload = JSON.stringify({
          name: String(raw.name ?? ""),
          model_id: raw.id ? String(raw.id) : null,
          character: String(raw.character ?? "default"),
          accent_color: String(raw.accent_color ?? "#D44032"),
          scale: Number(raw.scale ?? 1.0),
          accessories: Array.isArray(raw.accessories) ? raw.accessories.map(String) : [],
          default_voice: String(raw.default_voice ?? ""),
          personality: String(raw.personality ?? ""),
        });
        const res = await runPythonJson<{ model: unknown; stickModels: unknown[] }>(
          ["-c", "import json, sys; from faceless_shorts import sketch_assets; d=json.loads(sys.argv[1]); m=sketch_assets.save_stick_model(d['name'], model_id=d['model_id'], character=d['character'], accent_color=d['accent_color'], scale=d['scale'], accessories=d['accessories'], default_voice=d['default_voice'], personality=d['personality']); print(json.dumps({'model': m.to_dict(), 'stickModels': [x.to_dict() for x in sketch_assets.list_stick_models()]}))", payload],
          "Could not save stickman model.",
        );
        return json(res, 201);
      }),
    },
    "/api/stick-models/:id": {
      DELETE: api(async (req) => {
        const id = req.params.id ?? "";
        const res = await runPythonJson<{ deleted: boolean; stickModels: unknown[] }>(
          ["-c", "import json, sys; from faceless_shorts import sketch_assets; ok=sketch_assets.delete_stick_model(sys.argv[1]); print(json.dumps({'deleted': ok, 'stickModels': [x.to_dict() for x in sketch_assets.list_stick_models()]}))", id],
          "Could not delete stickman model.",
        );
        return json(res);
      }),
    },
    "/api/sketches/generate": {
      POST: api(async (req) => {
        const raw = (await req.json()) as { names?: unknown };
        const names = Array.isArray(raw.names) ? raw.names.map((n) => String(n).trim()).filter(Boolean) : [];
        if (!names.length) throw fail(400, "Provide at least one prop name to generate.");
        const res = await runTrackedPythonJson<{ saved: Record<string, string>; props: unknown[] }>(
          "sketches",
          `Generate SVG Props via agy CLI (${names.slice(0, 4).join(", ")})`,
          ["-c", "import json, sys; from faceless_shorts import sketch_assets; saved=sketch_assets.generate_svg_props_batch(json.loads(sys.argv[1])); print(json.dumps({'saved': saved, 'props': sketch_assets.list_props()}))", JSON.stringify(names)],
          "Could not generate SVG props.",
        );
        return json(res);
      }),
    },
    "/api/sketches/generate-backgrounds": {
      POST: api(async (req) => {
        const raw = (await req.json()) as { names?: unknown };
        const names = Array.isArray(raw.names) ? raw.names.map((n) => String(n).trim()).filter(Boolean) : [];
        if (!names.length) throw fail(400, "Provide at least one background scene name to generate.");
        const res = await runTrackedPythonJson<{ saved: Record<string, string>; backgrounds: unknown[] }>(
          "sketches",
          `Generate SVG Backgrounds via agy CLI (${names.slice(0, 4).join(", ")})`,
          ["-c", "import json, sys; from faceless_shorts import sketch_assets; saved=sketch_assets.generate_backgrounds_batch(json.loads(sys.argv[1])); print(json.dumps({'saved': saved, 'backgrounds': sketch_assets.list_custom_backgrounds()}))", JSON.stringify(names)],
          "Could not generate SVG background scenes.",
        );
        return json(res);
      }),
    },
    "/api/sketches/generate-character": {
      POST: api(async (req) => {
        const raw = (await req.json()) as Record<string, unknown>;
        const payload = JSON.stringify({
          name: String(raw.name ?? ""),
          kind: String(raw.kind ?? "man"),
          description: String(raw.description ?? ""),
          personality: String(raw.personality ?? ""),
          accessories: Array.isArray(raw.accessories) ? raw.accessories.map(String) : [],
        });
        await runTrackedPythonJson(
          "sketches",
          `Generate Custom Stickman Character via agy CLI (${String(raw.name ?? "character")})`,
          ["-c", "import json, sys; from faceless_shorts import sketch_assets; d=json.loads(sys.argv[1]); res=sketch_assets.generate_character_archetype_and_model(d['name'], kind=d['kind'], description=d['description'], personality=d['personality'], accessories=d['accessories']); print(json.dumps(res))", payload],
          "Could not generate custom stickman character.",
        );
        const answer = await myModels();
        broadcast({ type: "models", data: answer });
        return json(answer, 201);
      }),
    },
    "/api/videos/:name/project": { GET: api(async (req) => json(await videoProject(req.params.name))) },
    "/api/projects/:name/assets": { GET: api(async (req) => json(await projectAssets(req.params.name))) },
    "/api/projects/:name/file/:file": { GET: api((req) => new Response(Bun.file(projectAssetPath(req.params.name, req.params.file)))) },
    "/api/videos/:name/poster": { GET: api(async (req) => new Response(Bun.file(await poster(req.params.name)))) },
    "/api/videos/:name/file": {
      GET: api((req) => {
        const file = Bun.file(videoPath(req.params.name));
        const download = new URL(req.url).searchParams.has("download");
        return new Response(file, download ? { headers: { "content-disposition": `attachment; filename="${req.params.name}"` } } : undefined);
      }),
    },
  },
  fetch(req, srv) {
    if (new URL(req.url).pathname === "/api/ws") {
      if (!allowed(req, cfg.allowedHosts)) return json({ error: "forbidden" }, 403);
      if (srv.upgrade(req)) return undefined;
      return json({ error: "WebSocket upgrade failed" }, 400);
    }
    return json({ error: "not found" }, 404);
  },
  websocket: {
    open(ws) {
      sockets.add(ws);
      ws.send(JSON.stringify({ type: "job", job, queue }));
      if (currentModelTask) {
        ws.send(JSON.stringify({ type: "model_task", task: currentModelTask }));
      }
    },
    message() {
      // Server-push channel; client commands go through typed HTTP routes.
    },
    close(ws) {
      sockets.delete(ws);
    },
  },
});

console.log(`Faceless Shorts is at ${server.url}${phone}`);
