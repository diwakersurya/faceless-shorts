import { expect, test } from "bun:test";
import type { DraftScript } from "./shared/schema";
import { StoryboardStore, inferFlow } from "./storyboards";

const sampleScript: DraftScript = {
  title: "Midnight Phone Scroll",
  niche: "custom",
  target_duration: 30,
  hook: "Put the phone down.",
  scenes: [
    { index: 1, text: "Just five more minutes.", visual_prompt: "kid scrolling phone", motion: "punch_zoom_in", speaker: "main" },
    { index: 2, text: "Your exam is at 8 AM!", visual_prompt: "mom at bedroom door", motion: "pan_left", speaker: "other" },
  ],
  cta: "Sleep early!",
  tags: ["#shorts"],
};

test("StoryboardStore persists, updates, duplicates variants, and deletes in SQLite", () => {
  const store = new StoryboardStore(":memory:");
  try {
    const created = store.create({
      storyBrief: "A tired kid scrolling at midnight",
      language: "en",
      scriptEngine: "gemini",
      scriptModel: "gemini-4-hydrogen",
      script: sampleScript,
    });
    expect(created.name).toBe("Midnight Phone Scroll");
    expect(created.script.scenes.length).toBe(2);
    expect(store.list().length).toBe(1);

    const updated = store.update(created.id, { variantLabel: "Original" });
    expect(updated?.variantLabel).toBe("Original");

    const variant = store.duplicate(created.id, "Funny Twist");
    expect(variant).not.toBeNull();
    expect(variant!.id).not.toBe(created.id);
    expect(variant!.parentId).toBe(created.id);
    expect(variant!.variantLabel).toBe("Funny Twist");
    expect(store.list().length).toBe(2);

    // Editing the variant does not mutate the original
    const editedVariant = store.update(variant!.id, {
      script: { ...variant!.script, title: "Midnight Scroll (Twist)" },
    });
    expect(editedVariant?.script.title).toBe("Midnight Scroll (Twist)");
    expect(store.get(created.id)?.script.title).toBe("Midnight Phone Scroll");

    expect(store.remove(variant!.id)).toBe(true);
    expect(store.list().length).toBe(1);
  } finally {
    store.close();
  }
});

test("StoryboardStore keeps the chosen speech mode through update and duplicate", () => {
  const store = new StoryboardStore(":memory:");
  try {
    const created = store.create({ flow: "stickman", script: sampleScript });
    expect(created.speechMode).toBeNull();
    expect(store.update(created.id, { speechMode: "narrator" })?.speechMode).toBe("narrator");
    expect(store.update(created.id, { variantLabel: "x" })?.speechMode).toBe("narrator");
    const copy = store.duplicate(created.id);
    expect(copy?.speechMode).toBe("narrator");
    expect(copy?.flow).toBe("stickman");
  } finally {
    store.close();
  }
});

test("inferFlow sorts storyboards by how they were made", () => {
  const none = { manifestEngines: [], exportEngine: null, sceneEngines: [], hasClipsWithoutImages: false };
  expect(inferFlow(none)).toBe("faceless");
  expect(inferFlow({ ...none, manifestEngines: ["stickman", "stickman"], exportEngine: "gemini" })).toBe("stickman");
  expect(inferFlow({ ...none, manifestEngines: ["none"] })).toBe("faceless");
  expect(inferFlow({ ...none, exportEngine: "heygen" })).toBe("ai_video");
  expect(inferFlow({ ...none, sceneEngines: ["stickman"] })).toBe("stickman");
  expect(inferFlow({ ...none, hasClipsWithoutImages: true })).toBe("ai_video");
});

test("only storyboards saved without a flow are left to infer", () => {
  const store = new StoryboardStore(":memory:");
  try {
    const legacy = store.create({ script: sampleScript });
    store.create({ flow: "faceless", script: sampleScript });
    expect(store.listUnsorted().map((sb) => sb.id)).toEqual([legacy.id]);
    store.setFlow(legacy.id, "ai_video");
    expect(store.get(legacy.id)?.flow).toBe("ai_video");
    expect(store.listUnsorted()).toEqual([]);
  } finally {
    store.close();
  }
});
