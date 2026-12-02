import { expect, test } from "bun:test";
import type { DraftScript } from "./shared/schema";
import { StoryboardStore } from "./storyboards";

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
