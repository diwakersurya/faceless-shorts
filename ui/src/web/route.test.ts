import { describe, expect, test } from "bun:test";
import { exportPath, modelPath, parseModelParam, parseStoryboardParam, parseStudioStep, parseVideoParam, studioPath, viewFromPathname } from "./route";

const SAMPLE_UUID = "4b3c5e46-d6f1-4a2b-9c3d-1234567890ab";

describe("react-router URL helpers", () => {
  test("parses and validates studio steps and params", () => {
    expect(parseStudioStep(undefined)).toBe("story");
    expect(parseStudioStep("videos")).toBe("videos");
    expect(parseStudioStep("invalid")).toBe("story");
    expect(parseStoryboardParam(SAMPLE_UUID)).toBe(SAMPLE_UUID);
    expect(parseStoryboardParam("not-a-uuid")).toBeNull();
    expect(parseModelParam("cheeku")).toBe("cheeku");
    expect(parseModelParam("../bad")).toBeNull();
    expect(parseVideoParam("peppa-story.mp4")).toBe("peppa-story.mp4");
    expect(parseVideoParam("../etc/passwd")).toBeNull();
  });

  test("resolves workspace view from pathname", () => {
    expect(viewFromPathname("/")).toBe("studio");
    expect(viewFromPathname("/studio/voices")).toBe("studio");
    expect(viewFromPathname("/storyboards")).toBe("storyboards");
    expect(viewFromPathname("/projects")).toBe("storyboards");
    expect(viewFromPathname("/models")).toBe("models");
    expect(viewFromPathname("/models/cheeku")).toBe("models");
    expect(viewFromPathname("/exports")).toBe("exports");
    expect(viewFromPathname("/exports/peppa.mp4")).toBe("exports");
  });

  test("formats clean URLs for every section", () => {
    expect(studioPath("story")).toBe("/studio");
    expect(studioPath("export", SAMPLE_UUID)).toBe(`/studio/export?storyboard=${SAMPLE_UUID}`);
    expect(modelPath()).toBe("/models");
    expect(modelPath("cheeku")).toBe("/models/cheeku");
    expect(exportPath()).toBe("/exports");
    expect(exportPath("peppa.mp4")).toBe("/exports/peppa.mp4");
  });
});
