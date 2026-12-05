// Typed URL path builders & param validators for react-router routes:
//   /studio, /studio/:step (?storyboard=<uuid>)
//   /models, /models/:id
//   /exports, /exports/:video
import { modelId as modelIdSchema, storyboardId as storyboardIdSchema, videoName } from "../shared/schema";

export type AppView = "studio" | "storyboards" | "models" | "exports";
export type StudioStep = "story" | "storyboard" | "voices" | "videos" | "export";

const STUDIO_STEPS = new Set<StudioStep>(["story", "storyboard", "voices", "videos", "export"]);

export function parseStudioStep(raw: string | undefined): StudioStep {
  return raw && STUDIO_STEPS.has(raw as StudioStep) ? (raw as StudioStep) : "story";
}

export function parseStoryboardParam(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const parsed = storyboardIdSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

export function parseModelParam(raw: string | undefined): string | null {
  if (!raw) return null;
  const parsed = modelIdSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

export function parseVideoParam(raw: string | undefined): string | null {
  if (!raw) return null;
  const parsed = videoName.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

export function viewFromPathname(pathname: string): AppView {
  if (pathname.startsWith("/projects") || pathname.startsWith("/storyboards")) return "storyboards";
  if (pathname.startsWith("/models")) return "models";
  if (pathname.startsWith("/exports") || pathname.startsWith("/library")) return "exports";
  return "studio";
}

export function storyboardsPath(): string {
  return "/projects";
}

export function studioPath(step: StudioStep = "story", storyboardId?: string | null): string {
  const base = step === "story" ? "/studio" : `/studio/${step}`;
  return storyboardId ? `${base}?storyboard=${encodeURIComponent(storyboardId)}` : base;
}

export function modelPath(id?: string | null): string {
  return id ? `/models/${encodeURIComponent(id)}` : "/models";
}

export function exportPath(video?: string | null): string {
  return video ? `/exports/${encodeURIComponent(video)}` : "/exports";
}
