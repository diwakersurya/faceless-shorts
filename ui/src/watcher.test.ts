import { describe, expect, test } from "bun:test";
import { mkdtemp, rename, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ClipInboxWatcher, buildStandaloneVeoPrompt, expandHomePath } from "./watcher";

describe("ClipInboxWatcher & Veo prompt helper", () => {
  test("ignores pre-existing files and partial .crdownload files, imports newly completed mp4s", async () => {
    const dir = await mkdtemp(join(tmpdir(), "fs-watcher-"));
    try {
      // Pre-existing file that must NOT be imported
      await writeFile(join(dir, "old_download.mp4"), new Uint8Array(2048));

      const imported: { sbId: string; fileName: string }[] = [];
      const watcher = new ClipInboxWatcher(
        async (sbId, _fullPath, fileName) => {
          imported.push({ sbId, fileName });
          return { fileName, sceneIndex: imported.length, uploadedAs: `u-${fileName}`, importedAt: Date.now() };
        },
        () => {},
        { settleMs: 60, pollMs: 120 },
      );

      await watcher.start("4b3c5e46-d6f1-4a2b-9c3d-1234567890ab", dir);

      // Partial browser download should be ignored
      await writeFile(join(dir, "veo_clip_1.mp4.crdownload"), new Uint8Array(2048));
      await watcher.scanNow();
      await Bun.sleep(150);
      expect(imported.length).toBe(0);

      // Rename to final .mp4 (simulating browser download completion)
      await rename(join(dir, "veo_clip_1.mp4.crdownload"), join(dir, "veo_clip_1.mp4"));
      await watcher.scanNow();
      await Bun.sleep(200);

      expect(imported).toEqual([{ sbId: "4b3c5e46-d6f1-4a2b-9c3d-1234567890ab", fileName: "veo_clip_1.mp4" }]);
      expect(watcher.status().importedCount).toBe(1);
      expect(watcher.status().lastImported?.sceneIndex).toBe(1);

      watcher.stop();
      expect(watcher.status().active).toBe(false);
    } finally {
      await rm(dir, { recursive: true, force: true });
    }
  });

  test("builds standalone single-shot Veo prompt and expands ~ paths", () => {
    expect(expandHomePath("~/Downloads/faceless-clips")).toContain("Downloads/faceless-clips");
    const prompt = buildStandaloneVeoPrompt(
      {
        title: "Rainy Day",
        niche: "custom",
        target_duration: 20,
        hook: "",
        visual_style: "Bright 2D storybook",
        cta: "",
        tags: [],
        scenes: [
          { index: 1, text: "Look at the rain!", visual_prompt: "Cheeku looking out window", motion: "punch_zoom_in", speaker: "Cheeku" },
          { index: 2, text: "Let's jump!", visual_prompt: "Cheeku jumping in muddy puddle", motion: "pan_left", speaker: "Cheeku" },
        ],
      },
      { index: 2, text: "Let's jump!", visual_prompt: "Cheeku jumping in muddy puddle", motion: "pan_left", speaker: "Cheeku" },
      1,
      5.2,
    );
    expect(prompt).toContain("ONLY this single shot (Scene 2 of 2)");
    expect(prompt).toContain("Bright 2D storybook");
    expect(prompt).toContain("Cheeku jumping in muddy puddle");
    expect(prompt).toContain("Cheeku looking out window");
  });
});
