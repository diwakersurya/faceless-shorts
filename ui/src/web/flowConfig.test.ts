import { describe, expect, test } from "bun:test";
import type { Engine } from "./api";
import { FLOW_CONFIGS, detectFlow, filterFlowEngines, pickAllowedEngine } from "./flowConfig";

const mockTts: Engine[] = [
  { value: "macos", label: "macOS", available: true, usesPhoto: false },
  { value: "edge", label: "Edge", available: true, usesPhoto: false },
  { value: "gemini", label: "Gemini", available: false, usesPhoto: false },
];

const mockVideo: Engine[] = [
  { value: "none", label: "None", available: true, usesPhoto: false },
  { value: "manual", label: "Manual", available: true, usesPhoto: false },
  { value: "stickman", label: "Stickman", available: true, usesPhoto: true },
  { value: "stock", label: "Stock", available: false, usesPhoto: false },
  { value: "gemini", label: "Gemini Veo", available: true, usesPhoto: true },
  { value: "heygen", label: "HeyGen", available: false, usesPhoto: true },
];

describe("flowConfig", () => {
  test("detectFlow maps videoEngine to the right path", () => {
    expect(detectFlow("none")).toBe("faceless");
    expect(detectFlow("stickman")).toBe("stickman");
    expect(detectFlow("manual")).toBe("ai_video");
    expect(detectFlow("gemini")).toBe("ai_video");
    expect(detectFlow("heygen")).toBe("ai_video");
  });

  test("ai_video flow removes all local options (macos TTS, stickman, none, stock)", () => {
    const ai = FLOW_CONFIGS.ai_video;
    const tts = filterFlowEngines(mockTts, ai.allowedTtsEngines).map((e) => e.value);
    const vid = filterFlowEngines(mockVideo, ai.allowedVideoEngines).map((e) => e.value);

    expect(tts).toEqual(["edge", "gemini"]);
    expect(tts).not.toContain("macos");
    expect(vid).toEqual(["manual", "gemini", "heygen"]);
    expect(vid).not.toContain("none");
    expect(vid).not.toContain("stickman");
    expect(vid).not.toContain("stock");
    expect(ai.controls.showCameraMotion).toBe(false);
    expect(ai.controls.showImageEngineSelector).toBe(false);
  });

  test("faceless flow hides video engine selector, models cast, and video audio toggle", () => {
    const faceless = FLOW_CONFIGS.faceless;
    expect(faceless.controls.showVideoEngineSelector).toBe(false);
    expect(faceless.controls.showImageEngineSelector).toBe(true);
    expect(faceless.controls.showCameraMotion).toBe(true);
    expect(faceless.controls.showUseVideoAudioToggle).toBe(false);
    expect(faceless.controls.showModelsCast).toBe(false);
    expect(faceless.controls.showStickAssetsPanel).toBe(false);
  });

  test("pickAllowedEngine falls back from macos to edge when entering ai_video", () => {
    const picked = pickAllowedEngine("macos", mockTts, FLOW_CONFIGS.ai_video.allowedTtsEngines, "edge");
    expect(picked).toBe("edge");
  });
});
