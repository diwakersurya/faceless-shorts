// Turning a request into the Python command, and the Python tool's output into progress.
import type { RenderRequest } from "./shared/schema";

/** "why-foxes-hunt-20261126-091500.mp4": readable, and never the name of an earlier video. */
export function outputName(req: RenderRequest, now = new Date()) {
  const text = req.source === "preset" ? req.preset : req.source === "custom" ? (req.script?.title || "custom-short") : req.topic;
  const slug = text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
  const two = (n: number) => String(n).padStart(2, "0");
  // Local time, so the name matches the clock of the person who made it.
  const stamp = `${now.getFullYear()}${two(now.getMonth() + 1)}${two(now.getDate())}-${two(now.getHours())}${two(now.getMinutes())}${two(now.getSeconds())}`;
  return `${slug || "short"}-${stamp}.mp4`;
}

export type ExtraRenderPaths = {
  scriptJsonPath?: string;
  projectDir?: string;
  musicFilePath?: string;
  voiceoverPath?: string;
};

/** Arguments for `python`. Every value is joined to its flag with "=", so a topic that starts with "-" stays a value. */
export function buildArgs(req: RenderRequest, outputPath: string, extra: ExtraRenderPaths = {}) {
  const sourceArg = extra.scriptJsonPath
    ? `--script-json=${extra.scriptJsonPath}`
    : req.source === "preset"
      ? `--niche=${req.preset}`
      : `--topic=${req.topic}`;
  return [
    "-m",
    "faceless_shorts",
    "generate",
    sourceArg,
    `--language=${req.language}`,
    `--voice=${req.voice}`,
    ...(req.speechMode === "dialogue" ? ["--speech-mode=dialogue"] : []),
    ...(req.speechMode === "dialogue" && req.otherVoice ? [`--other-voice=${req.otherVoice}`] : []),
    ...(req.voiceMap && Object.keys(req.voiceMap).length ? [`--voice-map=${JSON.stringify(req.voiceMap)}`] : []),
    `--style=${req.subtitleStyle}`,
    `--art-style=${req.artStyle}`,
    `--transition=${req.transition}`,
    `--effects=${req.effects}`,
    ...(req.vfx && req.vfx !== "none" ? [`--vfx=${req.vfx}`] : []),
    `--quality=${req.quality}`,
    `--music=${req.music}`,
    ...(req.speechRate && req.speechRate !== "+0%" ? [`--rate=${req.speechRate}`] : []),
    ...(typeof req.musicVolume === "number" && req.musicVolume !== -18 ? [`--music-volume=${req.musicVolume}`] : []),
    ...(req.whoosh === true ? ["--whoosh"] : req.whoosh === false ? ["--no-whoosh"] : []),
    ...(req.voiceStyle ? [`--voice-style=${req.voiceStyle}`] : []),
    ...(req.subtitlesEnabled === false ? ["--no-subtitles"] : []),
    ...(req.subtitlePosition && req.subtitlePosition !== "auto" ? [`--subtitle-position=${req.subtitlePosition}`] : []),
    ...(req.wordsPerScreen ? [`--words-per-screen=${req.wordsPerScreen}`] : []),
    ...(req.watermark ? [`--watermark=${req.watermark}`] : []),
    ...(req.hookTitle ? [`--hook-title=${req.hookTitle}`] : []),
    ...(req.sceneCount ? [`--scenes=${req.sceneCount}`] : []),
    ...(req.tone ? [`--tone=${req.tone}`] : []),
    ...(extra.musicFilePath ? [`--music-file=${extra.musicFilePath}`] : []),
    ...(extra.voiceoverPath ? [`--voiceover=${extra.voiceoverPath}`] : []),
    ...(extra.projectDir ? [`--project-dir=${extra.projectDir}`] : []),
    ...(req.stage && req.stage !== "all" ? [`--stage=${req.stage}`] : []),
    ...(req.reuseVoiceover ? ["--reuse-voiceover"] : []),
    ...(req.reuseVisuals ? ["--reuse-visuals"] : []),
    ...(req.forceReuseVisuals ? ["--force-reuse-visuals"] : []),
    ...(req.useVideoAudio ? ["--use-video-audio"] : []),
    ...(req.regenerateScenes?.length ? req.regenerateScenes.map((n) => `--regenerate-scene=${n}`) : []),
    `--script-engine=${req.scriptEngine}`,
    ...(req.scriptModel ? [`--script-model=${req.scriptModel}`] : []),
    `--tts-engine=${req.ttsEngine}`,
    `--engine=${req.imageEngine}`,
    `--video-engine=${req.videoEngine}`,
    ...(req.featuring.length ? [`--featuring=${req.featuring.join(",")}`] : []),
    ...(req.progressBar ? [] : ["--no-progress-bar"]),
    `--output=${outputPath}`,
  ];
}

/** stage: 0 before the first step, then 1 to 5. percent: 0..100 overall progress; detail: human-readable current operation. */
export type Progress = {
  stage: number;
  scene: number | null;
  scenes: number | null;
  percent: number;
  detail: string;
};
export const START: Progress = { stage: 0, scene: null, scenes: null, percent: 0, detail: "Starting…" };

const clampPct = (n: number) => Math.max(0, Math.min(99, Math.round(n)));

/** Reads one line the Python tool printed. Lines that say nothing about progress leave it as it was. */
export function parseLine(line: string, p: Progress, stageMode: "voice" | "visuals" | "all" = "all"): Progress {
  const voiceOnly = stageMode === "voice";
  const visualsOnly = stageMode === "visuals";

  const total = line.match(/Scenes:\s*(\d+)/); // from the brief printed before the work starts
  if (total) return { ...p, scenes: Number(total[1]) };

  const stage = line.match(/\[(\d)(?:\.(\d))?\/5\]/); // "[2/5]", and "[2.5/5]" for the effects pass
  if (stage) {
    const s = Number(stage[1]);
    const sub = stage[2] ? Number(stage[2]) : 0;
    if (s === 1) {
      const pct = voiceOnly ? 5 : 4;
      const detail = line.includes("Reusing") ? "Reusing voiceover…" : "Generating voiceover…";
      return { ...p, stage: 1, scene: null, percent: Math.max(p.percent, pct), detail };
    }
    if (s === 2 && sub > 0) {
      const pct = visualsOnly ? 92 : 68;
      return { ...p, stage: 2, percent: Math.max(p.percent, pct), detail: "Compositing effects…" };
    }
    if (s === 2) {
      const pct = visualsOnly ? 10 : 22;
      return { ...p, stage: 2, scene: null, percent: Math.max(p.percent, pct), detail: "Preparing scene visuals…" };
    }
    if (s === 3) return { ...p, stage: 3, scene: null, percent: Math.max(p.percent, 74), detail: "Generating subtitles…" };
    if (s === 4) return { ...p, stage: 4, scene: null, percent: Math.max(p.percent, 80), detail: "Mastering audio…" };
    if (s === 5) return { ...p, stage: 5, scene: null, percent: Math.max(p.percent, 86), detail: "Encoding final video…" };
  }

  // Granular Stage 1: per-scene character voice synthesis & merge
  const voiceScene = line.match(/Scene (\d+)\/(\d+): Synthesizing voice \(([^)]+)\)/);
  if (voiceScene) {
    const cur = Number(voiceScene[1]);
    const tot = Number(voiceScene[2]);
    const who = voiceScene[3]!.split(",")[0]!.trim();
    const frac = (cur - 0.5) / Math.max(tot, 1);
    const pct = voiceOnly ? 8 + frac * 80 : 5 + frac * 14;
    return {
      ...p,
      stage: 1,
      scene: cur,
      scenes: tot,
      percent: Math.max(p.percent, clampPct(pct)),
      detail: `Voice ${cur}/${tot} (${who})…`,
    };
  }
  if (line.includes("Merging") && line.includes("character voice tracks")) {
    return { ...p, stage: 1, percent: Math.max(p.percent, voiceOnly ? 92 : 20), detail: "Merging character voices…" };
  }
  if (line.includes("Spoken duration:")) {
    return { ...p, stage: 1, percent: Math.max(p.percent, voiceOnly ? 98 : 21), detail: "Voiceover ready" };
  }

  // Granular Stage 2: per-scene visual generation, motion rendering, & transitions
  const scene = line.match(/Scene (\d+)(?:\/(\d+))?: (Generating|Rendering motion|Fetching|Fitting|Reusing|Queued AI visual)/);
  if (scene) {
    const cur = Number(scene[1]);
    const tot = scene[2] ? Number(scene[2]) : p.scenes;
    const verb = scene[3]!;
    const denom = Math.max(tot ?? cur, 1);
    const frac = (cur - 0.5) / denom;
    const [lo, hi] = visualsOnly ? [12, 92] : [23, 66];
    const pct = lo + frac * (hi - lo);
    const label =
      verb === "Reusing"
        ? `Scene ${cur}/${denom}: Reusing clip`
        : verb === "Rendering motion"
          ? `Scene ${cur}/${denom}: Rendering motion…`
          : verb === "Queued AI visual"
            ? `Scene ${cur}/${denom}: Generating image…`
            : `Scene ${cur}/${denom}: ${verb}…`;
    return {
      ...p,
      stage: 2,
      scene: cur,
      scenes: tot,
      percent: Math.max(p.percent, clampPct(pct)),
      detail: label,
    };
  }
  if (line.includes("Generating") && line.includes("AI visuals in parallel")) {
    const pct = visualsOnly ? 42 : 40;
    return { ...p, stage: 2, percent: Math.max(p.percent, pct), detail: "Generating scene images…" };
  }
  if (line.includes("Applying '") && line.includes("scene cuts")) {
    const pct = visualsOnly ? 94 : 68;
    return { ...p, stage: 2, percent: Math.max(p.percent, pct), detail: "Joining scene transitions…" };
  }

  // Granular Stage 5: FFmpeg encode progress
  const enc = line.match(/Encoding final video:\s*(\d+)%/);
  if (enc) {
    const raw = Number(enc[1]);
    const pct = 86 + (raw / 100) * 13;
    return {
      ...p,
      stage: 5,
      percent: Math.max(p.percent, clampPct(pct)),
      detail: `Encoding final video (${raw}%)…`,
    };
  }

  return p;
}

/** The line that says why a render failed: the Python exception if there is one, else the last thing printed. */
export function failureReason(log: string[]) {
  const lines = log.map((l) => l.trim()).filter(Boolean);
  return lines.findLast((l) => /^\w+(Error|Exception):/.test(l)) ?? lines.at(-1) ?? "The render stopped without saying why.";
}
