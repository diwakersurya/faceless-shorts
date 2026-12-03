// The one place the web app talks to the server.
import type { Progress } from "../render";
import type {
  CreateStoryboardPayload,
  DraftScript,
  EditModelPayload,
  ModelFields,
  RenderRequest,
  ReviseScriptRequest,
  ScriptRequest,
  Settings,
  UpdateStoryboardPayload,
} from "../shared/schema";
import type { SavedStoryboard } from "../storyboards";
import type { WatcherStatus } from "../watcher";

export type Choice = { value: string; label: string; description?: string | null; gender?: string; age?: string };
export type ScriptModelChoice = Choice & { engine: string; model?: string; available: boolean };
export type SubtitlePreview = { font: string; primary: string; highlight: string; outline: string; uppercase: boolean; wordsPerScreen: number };
export type SubtitleStyleChoice = Choice & { preview?: SubtitlePreview };
/** usesPhoto: the engine looks at your models' photos; the others get their descriptions as words. */
export type Engine = Choice & { available: boolean; usesPhoto: boolean };
/** Every list the form offers. The Python tool owns them; nothing here is hardcoded in the page. */
export type Options = {
  presets: (Choice & { scenes: number })[];
  languages: (Choice & { defaultVoice: string; voices: string[] })[];
  voices: (Choice & { language: string })[];
  subtitleStyles: SubtitleStyleChoice[];
  subtitlePositions: Choice[];
  vfx: Choice[];
  motions: Choice[];
  stickActions: Choice[];
  stickCharacters?: Choice[];
  artStyles: (Choice & { category: string })[];
  transitions: Choice[];
  effects: Choice[];
  qualities: Choice[];
  music: string[];
  scriptEngines: Engine[];
  scriptModels?: ScriptModelChoice[];
  ttsEngines: Engine[];
  imageEngines: Engine[];
  videoEngines: Engine[];
  gemini: { configured: boolean; source: string | null; ending: string | null; voices: Choice[]; defaultVoice: string };
  heygen?: { configured: boolean; source: string | null; ending: string | null };
  myModels: {
    kinds: Choice[];
    styles?: Choice[];
    maxFeatured: number;
    maxName: number;
    maxDescription: number;
    maxStyle?: number;
    maxPersonality?: number;
    describedByGemini: boolean;
    canGenerateWithAi?: boolean;
  };
  defaults: {
    language: string;
    voice: string;
    subtitleStyle: string;
    artStyle: string;
    transition: string;
    effects: string;
    quality: string;
    music: string;
    scriptEngine: string;
    ttsEngine: string;
    imageEngine: string;
    videoEngine: string;
  };
  settings: Settings;
};
export type Job = {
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
export type QueuedJob = { id: string; title: string; request: RenderRequest; queuedAt: number };
export type MyModel = {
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
export type MyModels = { folder: string; models: MyModel[]; changed?: MyModel };
export type VideoConfig = {
  videoEngine?: string;
  imageEngine?: string;
  ttsEngine?: string;
  scriptEngine?: string;
  scriptModel?: string;
  language?: string;
  voice?: string;
  speechMode?: string;
  useVideoAudio?: boolean;
  artStyle?: string;
  transition?: string;
  quality?: string;
  effects?: string;
  music?: string;
  subtitlesEnabled?: boolean;
  subtitleStyle?: string;
  featuring?: string[];
  sceneCount?: number;
};
export type Video = {
  name: string;
  size: number;
  createdAt: number;
  title: string | null;
  caption: string | null;
  tags: string[];
  hasProject?: boolean;
  config?: VideoConfig | null;
};
export type SavedProject = { script: DraftScript; project_dir: string; projectName: string | null; settings: Record<string, unknown> };
export type ProjectAssets = {
  projectName: string;
  voice: { durationSec: number; sceneDurations: number[]; url: string; updatedAt: number } | null;
  scenes: { index: number; imageUrl: string | null; clipUrl: string | null }[];
};
export type RenderPlanAction = "reuse" | "retime" | "reanimate" | "regenerate";
export type RenderPlan = {
  voice: { action: "reuse" | "regenerate"; reason: string };
  scenes: {
    index: number;
    engine: string;
    action: RenderPlanAction;
    reason: string;
    paid?: boolean;
    hasExistingClip?: boolean;
  }[];
  summary: {
    reuse: number;
    retime: number;
    reanimate: number;
    regenerate: number;
    paidRegenerate?: number;
    existingClipsReplaced?: number;
  };
};
export type { SavedStoryboard, WatcherStatus };

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch("/api" + path, init);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || res.statusText);
  return body as T;
}

const send = (method: string, data?: unknown): RequestInit => ({
  method,
  ...(data === undefined ? {} : { body: JSON.stringify(data), headers: { "content-type": "application/json" } }),
});
const at = (name: string) => "/videos/" + encodeURIComponent(name);
const model = (id: string) => "/models/" + encodeURIComponent(id);

export const api = {
  options: () => call<Options>("/options"),
  saveSettings: (settings: Settings) => call<Settings>("/settings", send("PUT", settings)),
  draftScript: (request: ScriptRequest) => call<{ script: DraftScript }>("/script", send("POST", request)),
  reviseScript: (request: ReviseScriptRequest) => call<{ script: DraftScript }>("/script/revise", send("POST", request)),
  storyboards: () => call<{ storyboards: SavedStoryboard[] }>("/storyboards"),
  createStoryboard: (payload: CreateStoryboardPayload) => call<{ storyboard: SavedStoryboard; storyboards: SavedStoryboard[] }>("/storyboards", send("POST", payload)),
  updateStoryboard: (id: string, payload: UpdateStoryboardPayload) =>
    call<{ storyboard: SavedStoryboard; storyboards: SavedStoryboard[] }>(`/storyboards/${encodeURIComponent(id)}`, send("PATCH", payload)),
  duplicateStoryboard: (id: string, variantLabel?: string) =>
    call<{ storyboard: SavedStoryboard; storyboards: SavedStoryboard[] }>(`/storyboards/${encodeURIComponent(id)}/duplicate`, send("POST", { variantLabel })),
  deleteStoryboard: (id: string) =>
    call<{ deleted: string; storyboards: SavedStoryboard[] }>(`/storyboards/${encodeURIComponent(id)}`, send("DELETE")),
  uploadFile: (file: File) => {
    const form = new FormData();
    form.set("file", file);
    return call<{ file: string; name: string }>("/uploads", { method: "POST", body: form });
  },
  voicePreviewUrl: (params: { engine: string; voice: string; language: string; rate?: string; voiceStyle?: string }) => {
    const qs = new URLSearchParams({ engine: params.engine, voice: params.voice, language: params.language });
    if (params.rate) qs.set("rate", params.rate);
    if (params.voiceStyle) qs.set("voiceStyle", params.voiceStyle);
    return `/api/voice-preview?${qs.toString()}`;
  },
  job: () => call<{ job: Job | null; queue: QueuedJob[] }>("/job"),
  renderPlan: (request: RenderRequest) => call<RenderPlan>("/plan", send("POST", request)),
  start: (request: RenderRequest) => call<{ job: Job; queue: QueuedJob[]; queued: boolean }>("/job", send("POST", request)),
  cancel: () => call<{ job: Job; queue: QueuedJob[] }>("/job", send("DELETE")),
  removeQueued: (id: string) => call<{ job: Job | null; queue: QueuedJob[] }>(`/queue/${encodeURIComponent(id)}`, send("DELETE")),
  videos: () => call<{ videos: Video[] }>("/videos"),
  videoProject: (name: string) => call<SavedProject>(`${at(name)}/project`),
  projectAssets: (name: string) => call<ProjectAssets>(`/projects/${encodeURIComponent(name)}/assets`),
  deleteVideo: (name: string) => call<{ deleted: string }>(at(name), send("DELETE")),
  videoUrl: (name: string) => `/api${at(name)}/file`,
  posterUrl: (name: string) => `/api${at(name)}/poster`,
  downloadUrl: (name: string) => `/api${at(name)}/file?download`,
  myModels: () => call<MyModels>("/models"),
  addModel: (photo: File, fields: ModelFields) => {
    const form = new FormData();
    form.set("photo", photo);
    for (const [name, value] of Object.entries(fields)) form.set(name, value ?? "");
    return call<MyModels>("/models", { method: "POST", body: form });
  },
  generateModel: (fields: ModelFields) => call<MyModels>("/models/generate", send("POST", fields)),
  editModel: (id: string, fields: EditModelPayload) => call<MyModels>(model(id), send("PATCH", fields)),
  replaceModelPhoto: (id: string, photo: File, fields: ModelFields) => {
    const form = new FormData();
    form.set("photo", photo);
    for (const [name, value] of Object.entries(fields)) form.set(name, value ?? "");
    return call<MyModels>(model(id), { method: "PATCH", body: form });
  },
  deleteModel: (id: string) => call<MyModels>(model(id), send("DELETE")),
  modelPhotoUrl: (m: MyModel) => `/api${model(m.id)}/photo?v=${m.updated || m.created}`,
  watcherStatus: () => call<WatcherStatus>("/watcher"),
  startWatcher: (storyboardId: string, folder?: string) => call<WatcherStatus>("/watcher/start", send("POST", { storyboardId, folder })),
  stopWatcher: () => call<WatcherStatus>("/watcher/stop", send("POST")),
};
