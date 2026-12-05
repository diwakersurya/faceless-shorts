import { z } from "zod";

/** A choice as the Python tool names it (a voice, a style, a preset...). */
const key = z.string().regex(/^[\w-]{1,60}$/);

/** Safe uploaded file name stored under output/.uploads/. */
export const uploadName = z.string().regex(/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}$/);

/** Safe project folder name stored under output/.projects/. */
export const projectName = z.string().regex(/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}$/);

/** Saved storyboard UUID id in SQLite. */
export const storyboardId = z.string().uuid();

/** One of your models, as the Python tool names its folder. */
export const modelId = z.string().regex(/^[a-z0-9][a-z0-9-]{0,39}$/);

export const flowIdSchema = z.enum(["faceless", "ai_video", "stickman"]);
export type FlowId = z.infer<typeof flowIdSchema>;
export const speechModeSchema = z.enum(["narrator", "dialogue"]);
export type SpeechMode = z.infer<typeof speechModeSchema>;

export const explainerSchema = z
  .object({
    template: z.enum(["callout", "comparison", "chart", "stat", "flow", "checklist"]).optional(),
    theme: z.enum(["paper", "chalkboard", "slate"]).optional(),
    hostPose: z.string().max(32).optional(),
    icon: z.string().max(40).optional(),
    headline: z.string().max(120).optional(),
    triggerWord: z.string().max(40).optional(),
  })
  .passthrough()
  .nullable()
  .optional();

/** The five steps the Python tool reports as "[n/5]". */
export const STAGES = ["Voiceover", "Visuals", "Subtitles", "Audio", "Final assembly"] as const;

export const stickActorSchema = z
  .object({
    name: z.string().max(40).optional(),
    model: z.string().max(40).nullable().optional(),
    action: z.string().max(40).optional(),
    character: z.string().max(24).nullable().optional(),
    bubble: z.string().max(60).nullable().optional(),
    accessories: z.array(z.string().max(40)).max(6).optional(),
    prop: z.string().max(40).nullable().optional(),
    accent_color: z.string().max(20).nullable().optional(),
  })
  .passthrough();

export const stickSchema = z
  .object({
    action: z.string().max(40).optional(),
    other: z.string().max(40).nullable().optional(),
    character: z.string().max(24).nullable().optional(),
    other_character: z.string().max(24).nullable().optional(),
    bubble: z.string().max(60).nullable().optional(),
    other_bubble: z.string().max(60).nullable().optional(),
    headline: z.string().max(160).nullable().optional(),
    background: z.string().max(40).nullable().optional(),
    setting: z.string().max(40).nullable().optional(),
    objects: z.array(z.string().max(40)).max(6).optional(),
    props: z.array(z.string().max(40)).max(6).optional(),
    actors: z.array(stickActorSchema).max(6).optional(),
  })
  .passthrough()
  .nullable()
  .optional();

export const blenderSchema = z
  .object({
    action: z.string().max(40).optional(),
    camera: z.string().max(40).optional(),
    mood: z.string().max(40).optional(),
    set_name: z.string().max(120).optional(),
  })
  .nullable()
  .optional();

export const sceneSchema = z.object({
  index: z.number().int().min(1).max(30),
  text: z.string().trim().min(1, "Scene text cannot be empty").max(1500),
  visual_prompt: z.string().trim().max(1500).default(""),
  motion: z.string().max(60).default("punch_zoom_in"),
  duration_estimate: z.number().positive().max(60).optional(),
  stick: stickSchema,
  explainer: explainerSchema,
  blender: blenderSchema,
  featuring: z.array(modelId).max(10).nullable().optional(),
  seed: z.number().int().min(0).max(2147483647).nullable().optional(),
  video_engine: key.nullable().optional(),
  media_path: z.string().max(500).nullable().optional(),
  headline: z.string().max(200).nullable().optional(),
  speaker: z.string().trim().max(60).nullable().optional(),
  voice: key.nullable().optional(),
});
export type SceneDraft = z.infer<typeof sceneSchema>;

export const draftScriptSchema = z.object({
  title: z.string().trim().min(1).max(300),
  niche: z.string().trim().max(300).default("custom"),
  target_duration: z.number().int().min(5).max(300).default(45),
  hook: z.string().trim().max(800).default(""),
  visual_style: z.string().trim().max(1000).optional(),
  cast: z.record(z.string().max(60), z.string().max(200)).optional(),
  scenes: z.array(sceneSchema).min(1, "Add at least one scene").max(20),
  cta: z.string().trim().max(500).default(""),
  tags: z.array(z.string().max(100)).max(30).default([]),
});
export type DraftScript = z.infer<typeof draftScriptSchema>;

export const reviseScriptSchema = z.object({
  script: draftScriptSchema,
  feedback: z.string().trim().min(2, "Enter feedback for how to improve the storyboard").max(1500),
  flow: flowIdSchema.optional(),
  language: key.default("en"),
  scriptEngine: key.default("agy"),
  scriptModel: z.string().trim().max(120).default(""),
  stickman: z.boolean().default(false),
  dialogue: z.boolean().default(false),
  featuring: z.array(modelId).max(10).default([]),
});
export type ReviseScriptRequest = z.infer<typeof reviseScriptSchema>;

export const scriptRequestSchema = z.object({
  source: z.enum(["topic", "preset"]),
  topic: z.string().trim().max(1500).default(""),
  preset: z.string().default(""),
  flow: flowIdSchema.optional(),
  language: key.default("en"),
  scriptEngine: key.default("agy"),
  scriptModel: z.string().trim().max(120).default(""),
  sceneCount: z.number().int().min(2).max(12).nullable().optional(),
  tone: z.string().trim().max(200).default(""),
  stickman: z.boolean().default(false),
  dialogue: z.boolean().default(false),
  featuring: z.array(modelId).max(10).default([]),
});
export type ScriptRequest = z.infer<typeof scriptRequestSchema>;

export const createStoryboardSchema = z.object({
  name: z.string().trim().min(1).max(160).optional(),
  flow: flowIdSchema.optional(),
  speechMode: speechModeSchema.optional(),
  parentId: storyboardId.nullable().optional(),
  sourceProject: projectName.nullable().optional(),
  variantLabel: z.string().trim().max(60).optional(),
  storyBrief: z.string().trim().max(1500).optional(),
  language: key.optional(),
  scriptEngine: key.optional(),
  scriptModel: z.string().trim().max(120).optional(),
  carryForward: z
    .object({
      visuals: z.boolean().default(true),
      audio: z.boolean().default(true),
      subtitles: z.boolean().default(true),
    })
    .optional(),
  script: draftScriptSchema,
});
export type CreateStoryboardPayload = z.infer<typeof createStoryboardSchema>;

export const updateStoryboardSchema = z.object({
  name: z.string().trim().min(1).max(160).optional(),
  flow: flowIdSchema.optional(),
  speechMode: speechModeSchema.optional(),
  variantLabel: z.string().trim().max(60).optional(),
  storyBrief: z.string().trim().max(1500).optional(),
  language: key.optional(),
  scriptEngine: key.optional(),
  scriptModel: z.string().trim().max(120).optional(),
  script: draftScriptSchema.optional(),
});
export type UpdateStoryboardPayload = z.infer<typeof updateStoryboardSchema>;

export const duplicateStoryboardSchema = z.object({
  variantLabel: z.string().trim().max(60).optional(),
});

export const watcherStartSchema = z.object({
  storyboardId,
  folder: z.string().trim().max(500).optional(),
});
export type WatcherStartPayload = z.infer<typeof watcherStartSchema>;

/** One render, as the form sends it and the server checks it. */
export const renderRequest = z
  .object({
    source: z.enum(["topic", "preset", "custom"]),
    topic: z.string().trim().max(200),
    preset: z.string(),
    script: draftScriptSchema.nullable().optional(),
    sceneCount: z.number().int().min(2).max(12).nullable().optional(),
    tone: z.string().trim().max(200).optional(),
    language: key,
    voice: key,
    speechMode: z.enum(["narrator", "dialogue"]).optional(),
    otherVoice: key.nullable().optional(),
    voiceMap: z.record(z.string().max(60), key).optional(),
    subtitleStyle: key,
    artStyle: key,
    transition: key,
    effects: key,
    vfx: key.optional(),
    quality: key,
    music: key,
    speechRate: z.string().regex(/^[+-]\d{1,2}%$/).optional(),
    musicVolume: z.number().min(-40).max(0).optional(),
    whoosh: z.boolean().nullable().optional(),
    voiceStyle: z.string().trim().max(160).optional(),
    subtitlesEnabled: z.boolean().optional(),
    subtitlePosition: key.optional(),
    wordsPerScreen: z.number().int().min(1).max(6).nullable().optional(),
    watermark: z.string().trim().max(60).optional(),
    hookTitle: z.string().trim().max(100).optional(),
    customMusicFile: uploadName.nullable().optional(),
    customVoiceoverFile: uploadName.nullable().optional(),
    projectName: projectName.nullable().optional(),
    stage: z.enum(["voice", "visuals", "all"]).optional(),
    reuseVoiceover: z.boolean().optional(),
    reuseVisuals: z.boolean().optional(),
    forceReuseVisuals: z.boolean().optional(),
    useVideoAudio: z.boolean().optional(),
    regenerateScenes: z.array(z.number().int().min(1).max(20)).max(20).optional(),
    scriptEngine: key,
    scriptModel: z.string().trim().max(120).optional(),
    ttsEngine: key,
    imageEngine: key,
    videoEngine: key,
    /** Your models in every scene (the Python tool says how many a short may have). */
    featuring: z.array(modelId).max(10),
    progressBar: z.boolean(),
  })
  .superRefine((r, ctx) => {
    if (r.source === "topic" && r.topic.length < 3) ctx.addIssue({ code: "custom", path: ["topic"], message: "Describe the topic in at least 3 characters" });
    if (r.source === "preset" && !key.safeParse(r.preset).success) ctx.addIssue({ code: "custom", path: ["preset"], message: "Pick a preset" });
    if (r.source === "custom" && (!r.script || r.script.scenes.length === 0)) ctx.addIssue({ code: "custom", path: ["script"], message: "Add at least one scene to your script" });
  });
export type RenderRequest = z.infer<typeof renderRequest>;

/** A finished video's file name. It comes from the address bar and from requests, so it is always checked. */
export const videoName = z.string().regex(/^[\w-]{1,120}\.mp4$/);

/** A model's editable fields. The limits come from the Python tool (options.myModels), which checks them again. */
export const modelFields = (limits: { maxName: number; maxDescription: number; maxStyle?: number; maxPersonality?: number }) =>
  z.object({
    name: z.string().trim().min(1, "Give the model a name").max(limits.maxName, `At most ${limits.maxName} characters`),
    kind: key,
    description: z.string().trim().max(limits.maxDescription, `At most ${limits.maxDescription} characters`),
    style: z.string().trim().max(limits.maxStyle ?? 80, `At most ${limits.maxStyle ?? 80} characters`).default(""),
    personality: z.string().trim().max(limits.maxPersonality ?? 300, `At most ${limits.maxPersonality ?? 300} characters`).default(""),
    defaultVoice: z.string().trim().max(60).default(""),
  });
export type ModelFields = z.infer<ReturnType<typeof modelFields>>;
/** What the server accepts before the Python tool applies the exact limits. */
export const anyModelFields = modelFields({ maxName: 100, maxDescription: 1000, maxStyle: 120, maxPersonality: 600 });
export const editModelSchema = anyModelFields.extend({
  regenerate: z.boolean().optional(),
  editPrompt: z.string().trim().max(500).optional(),
});
export type EditModelPayload = z.infer<typeof editModelSchema>;

export const settings = z.object({
  /** Left out: the saved key stays as it is. Empty: the saved key is forgotten. */
  geminiKey: z
    .string()
    .trim()
    .max(200)
    // Google checks the key when it is saved (config --gemini-key); here only spaces inside it are refused.
    // Keys are not always letters, digits, - and _: newer ones look like "AQ.Ab8…".
    .regex(/^\S*$/, "A Gemini API key has no spaces in it")
    .optional(),
  heygenKey: z
    .string()
    .trim()
    .max(300)
    .regex(/^\S*$/, "A HeyGen API key has no spaces in it")
    .optional(),
  downloadsFolder: z.string().trim().max(300).optional(),
});
export type Settings = z.infer<typeof settings>;
