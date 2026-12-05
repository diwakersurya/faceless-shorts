// Declarative configuration for each Studio creation flow.
// Keeps the underlying pipeline/core identical while restricting visible engines and controls per flow
// so users only see options that apply to the path they chose.
import type { Engine } from "./api";

export type FlowId = "faceless" | "ai_video" | "stickman";

export type FlowControls = {
  showVideoEngineSelector: boolean;
  showImageEngineSelector: boolean;
  showUseVideoAudioToggle: boolean;
  showModelsCast: boolean;
  showSceneModelsOverride: boolean;
  showCameraMotion: boolean;
  showSpeakerField: boolean;
  showStickAssetsPanel: boolean;
  showStickSceneControls: boolean;
  showManualClipTools: boolean;
  showVisualStyleGuide: boolean;
  showRemotionNote: boolean;
};

export type FlowConfig = {
  id: FlowId;
  label: string;
  description: string;
  defaults: {
    videoEngine: string;
    imageEngine?: string;
    ttsEngine?: string;
    speechMode: "narrator" | "dialogue";
    useVideoAudio?: boolean;
  };
  allowedVideoEngines: string[];
  allowedImageEngines: string[];
  allowedTtsEngines: string[];
  controls: FlowControls;
};

export const FLOW_CONFIGS: Record<FlowId, FlowConfig> = {
  faceless: {
    id: "faceless",
    label: "Path 1 · Faceless Reel",
    description: "Narration + AI images (agy) + Ken Burns & Remotion composability (low cost, $0).",
    defaults: {
      videoEngine: "none",
      imageEngine: "agy",
      speechMode: "narrator",
      useVideoAudio: false,
    },
    allowedVideoEngines: ["none"],
    allowedImageEngines: ["agy", "gemini", "procedural"],
    allowedTtsEngines: ["macos", "edge", "gemini"],
    controls: {
      showVideoEngineSelector: false,
      showImageEngineSelector: true,
      showUseVideoAudioToggle: false,
      showModelsCast: false,
      showSceneModelsOverride: false,
      showCameraMotion: true,
      showSpeakerField: false,
      showStickAssetsPanel: false,
      showStickSceneControls: false,
      showManualClipTools: false,
      showVisualStyleGuide: true,
      showRemotionNote: true,
    },
  },
  ai_video: {
    id: "ai_video",
    label: "Path 2 · Rich AI Video",
    description: "AI video scenes (Gemini Web / Flow, Veo, HeyGen) with consistent Portrait + Attributes models.",
    defaults: {
      videoEngine: "manual",
      ttsEngine: "edge",
      speechMode: "dialogue",
    },
    // Cloud/AI-only engines: all local renderers (none, stickman, macos TTS) are hidden in AI mode.
    allowedVideoEngines: ["manual", "gemini", "heygen"],
    allowedImageEngines: [],
    allowedTtsEngines: ["edge", "gemini"],
    controls: {
      showVideoEngineSelector: true,
      showImageEngineSelector: false,
      showUseVideoAudioToggle: true,
      showModelsCast: true,
      showSceneModelsOverride: true,
      showCameraMotion: false,
      showSpeakerField: true,
      showStickAssetsPanel: false,
      showStickSceneControls: false,
      showManualClipTools: true,
      showVisualStyleGuide: true,
      showRemotionNote: false,
    },
  },
  stickman: {
    id: "stickman",
    label: "Path 3 · Stickman Explainer",
    description: "Pro whiteboard & sketch explainer reels (Remotion + RoughJS) with charts, VS splits & word-synced stickman host.",
    defaults: {
      videoEngine: "stickman",
      speechMode: "narrator",
      useVideoAudio: false,
    },
    allowedVideoEngines: ["stickman"],
    allowedImageEngines: [],
    allowedTtsEngines: ["macos", "edge", "gemini"],
    controls: {
      showVideoEngineSelector: false,
      showImageEngineSelector: false,
      showUseVideoAudioToggle: false,
      showModelsCast: false,
      showSceneModelsOverride: false,
      showCameraMotion: false,
      showSpeakerField: false,
      showStickAssetsPanel: false,
      showStickSceneControls: false,
      showManualClipTools: false,
      showVisualStyleGuide: false,
      showRemotionNote: true,
    },
  },
};

export const FLOW_ORDER: FlowId[] = ["faceless", "ai_video", "stickman"];

export function detectFlow(videoEngine: string | null | undefined): FlowId {
  if (!videoEngine || videoEngine === "none") return "faceless";
  if (videoEngine === "stickman") return "stickman";
  return "ai_video";
}

export function getFlowConfig(videoEngine: string | null | undefined): FlowConfig {
  return FLOW_CONFIGS[detectFlow(videoEngine)];
}

export function filterFlowEngines(engines: Engine[], allowed: string[]): Engine[] {
  if (allowed.length === 0) return [];
  const allowSet = new Set(allowed);
  return engines.filter((e) => allowSet.has(e.value));
}

export function pickAllowedEngine(current: string, engines: Engine[], allowed: string[], preferred?: string): string {
  const filtered = filterFlowEngines(engines, allowed);
  if (filtered.some((e) => e.value === current && e.available)) return current;
  if (preferred && filtered.some((e) => e.value === preferred && e.available)) return preferred;
  return filtered.find((e) => e.available)?.value ?? filtered[0]?.value ?? preferred ?? current;
}
