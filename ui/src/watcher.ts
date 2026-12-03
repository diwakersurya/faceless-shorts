// Watch-folder auto-importer: monitors a local folder (e.g. ~/Downloads/faceless-clips or ~/Downloads)
// and automatically imports newly downloaded clips into the next missing scene of the active storyboard.
import { type FSWatcher, existsSync, watch } from "node:fs";
import { mkdir, readdir, stat } from "node:fs/promises";
import { homedir } from "node:os";
import { extname, join, resolve } from "node:path";
import type { DraftScript, SceneDraft } from "./shared/schema";

export const DEFAULT_WATCH_DIR = join(homedir(), "Downloads", "faceless-clips");

export const WATCHABLE_CLIP_EXTS = new Set([".mp4", ".mov", ".webm", ".jpg", ".jpeg", ".png", ".webp"]);

export type ImportedClipEvent = {
  fileName: string;
  sceneIndex: number;
  uploadedAs: string;
  importedAt: number;
};

export type WatcherStatus = {
  active: boolean;
  folder: string;
  defaultFolder: string;
  storyboardId: string | null;
  importedCount: number;
  lastImported: ImportedClipEvent | null;
  error: string | null;
};

/** Expand a leading "~" to the current user's home directory and normalize to an absolute path. */
export function expandHomePath(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return DEFAULT_WATCH_DIR;
  if (trimmed === "~") return homedir();
  if (trimmed.startsWith("~/") || trimmed.startsWith("~\\")) {
    return resolve(join(homedir(), trimmed.slice(2)));
  }
  return resolve(trimmed);
}

/** Build a standalone single-shot Veo prompt for a scene (shared by Connector API & CLI scripts). */
export function buildStandaloneVeoPrompt(
  script: DraftScript,
  scene: SceneDraft,
  sceneIndex: number,
  targetDurationSec: number | null,
  includeSpokenAudio = false,
): string {
  const sec = targetDurationSec ? Math.min(8, Math.max(3, Math.round(targetDurationSec))) : 6;
  const parts: string[] = [
    `Generate ONE standalone vertical 9:16 video clip (~${sec}s) for ONLY this single shot (Scene ${sceneIndex + 1} of ${script.scenes.length}). Single continuous shot, no text overlays, no watermarks, no montage of other scenes.`,
  ];
  if (script.visual_style?.trim()) {
    parts.push(`Visual style: ${script.visual_style.trim()}.`);
  }
  const shot = (scene.visual_prompt || scene.text || "").trim();
  if (shot) parts.push(`Shot: ${shot}.`);
  const speakers = new Set(script.scenes.map((sc) => (sc.speaker || "").trim()).filter(Boolean));
  const speaker = (scene.speaker || "").trim();
  const isCharacterSpeaking = speakers.size > 1 || (Boolean(speaker) && speaker.toLowerCase() !== "narrator");
  if (includeSpokenAudio && scene.text?.trim()) {
    if (isCharacterSpeaking) {
      const who = speaker || "the character";
      parts.push(
        `ON-CAMERA CHARACTER DIALOGUE (NO off-screen narrator): ${who} speaks directly on camera with expressive face and natural lip-sync, saying: "${scene.text.trim()}". Only ${who} speaks on screen with matching ambient sound.`,
      );
    } else {
      parts.push(`Voiceover narration: "${scene.text.trim()}". Include natural ambient sound.`);
    }
  } else if (isCharacterSpeaking) {
    const who = speaker || "the character";
    parts.push(`Action: ${who} is visibly speaking on camera with expressive facial animation and natural lip movement (NO off-screen narrator; ambient audio only, no background music).`);
  }
  if (sceneIndex > 0) {
    const prev = script.scenes[sceneIndex - 1];
    const prevHint = (prev?.visual_prompt || prev?.text || "").slice(0, 90).trim();
    if (prevHint) parts.push(`Visual continuity from previous shot: ${prevHint}.`);
  }
  return parts.join(" ");
}

function isCandidateFile(name: string): boolean {
  if (!name || name.startsWith(".")) return false;
  const lower = name.toLowerCase();
  if (lower.endsWith(".crdownload") || lower.endsWith(".part") || lower.endsWith(".download") || lower.endsWith(".tmp")) {
    return false;
  }
  return WATCHABLE_CLIP_EXTS.has(extname(lower));
}

export class ClipInboxWatcher {
  private fsWatcher: FSWatcher | null = null;
  private pollTimer: ReturnType<typeof setInterval> | null = null;
  private seen = new Set<string>();
  private inFlight = new Set<string>();
  private active = false;
  private folder = DEFAULT_WATCH_DIR;
  private storyboardId: string | null = null;
  private importedCount = 0;
  private lastImported: ImportedClipEvent | null = null;
  private error: string | null = null;
  private readonly settleMs: number;
  private readonly pollMs: number;

  constructor(
    private readonly onClipReady: (storyboardId: string, fullPath: string, fileName: string) => Promise<ImportedClipEvent | null>,
    private readonly onStatusChange: (status: WatcherStatus) => void,
    opts?: { settleMs?: number; pollMs?: number },
  ) {
    this.settleMs = opts?.settleMs ?? 500;
    this.pollMs = opts?.pollMs ?? 1200;
  }

  status(): WatcherStatus {
    return {
      active: this.active,
      folder: this.folder,
      defaultFolder: DEFAULT_WATCH_DIR,
      storyboardId: this.storyboardId,
      importedCount: this.importedCount,
      lastImported: this.lastImported,
      error: this.error,
    };
  }

  async start(storyboardId: string, rawFolder?: string): Promise<WatcherStatus> {
    this.stop(false);
    const dir = expandHomePath(rawFolder || this.folder || DEFAULT_WATCH_DIR);
    await mkdir(dir, { recursive: true });

    // Snapshot existing files so pre-existing downloads in ~/Downloads are never touched.
    const existing = await readdir(dir).catch(() => [] as string[]);
    this.seen = new Set(existing);
    this.inFlight.clear();
    this.folder = dir;
    this.storyboardId = storyboardId;
    this.importedCount = 0;
    this.lastImported = null;
    this.error = null;
    this.active = true;

    try {
      this.fsWatcher = watch(dir, (_event, fileName) => {
        if (typeof fileName === "string" && isCandidateFile(fileName)) {
          void this.considerFile(fileName);
        }
      });
      this.fsWatcher.on("error", (err) => {
        this.error = err instanceof Error ? err.message : String(err);
        this.emit();
      });
    } catch (err) {
      this.error = err instanceof Error ? err.message : String(err);
    }

    // Lightweight polling safety net catches browser rename-on-complete (.crdownload -> .mp4) reliably on macOS.
    this.pollTimer = setInterval(() => {
      void this.scanNow();
    }, this.pollMs);

    this.emit();
    return this.status();
  }

  stop(emitUpdate = true): WatcherStatus {
    if (this.fsWatcher) {
      this.fsWatcher.close();
      this.fsWatcher = null;
    }
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
    this.active = false;
    this.inFlight.clear();
    if (emitUpdate) this.emit();
    return this.status();
  }

  async scanNow(): Promise<void> {
    if (!this.active || !this.storyboardId) return;
    const files = await readdir(this.folder).catch(() => [] as string[]);
    for (const fileName of files) {
      if (!this.seen.has(fileName) && isCandidateFile(fileName)) {
        void this.considerFile(fileName);
      }
    }
  }

  private async considerFile(fileName: string): Promise<void> {
    if (!this.active || !this.storyboardId) return;
    if (this.seen.has(fileName) || this.inFlight.has(fileName)) return;
    const fullPath = join(this.folder, fileName);
    if (!existsSync(fullPath)) return;

    this.inFlight.add(fileName);
    try {
      const s1 = await stat(fullPath).catch(() => null);
      if (!s1 || !s1.isFile()) return;
      await Bun.sleep(this.settleMs);
      if (!this.active || !this.storyboardId) return;
      const s2 = await stat(fullPath).catch(() => null);
      if (!s2 || !s2.isFile()) return;
      // File still growing or empty — wait for the next poll cycle.
      if (s2.size !== s1.size || s2.size < 1024) return;

      this.seen.add(fileName);
      const imported = await this.onClipReady(this.storyboardId, fullPath, fileName);
      if (imported) {
        this.importedCount += 1;
        this.lastImported = imported;
        this.error = null;
        this.emit();
      }
    } catch (err) {
      this.error = err instanceof Error ? err.message : String(err);
      this.emit();
    } finally {
      this.inFlight.delete(fileName);
    }
  }

  private emit() {
    this.onStatusChange(this.status());
  }
}
