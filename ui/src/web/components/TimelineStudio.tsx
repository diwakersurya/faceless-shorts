import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { MultiSelector } from "@astryxdesign/core/MultiSelector";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { Selector } from "@astryxdesign/core/Selector";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Switch } from "@astryxdesign/core/Switch";
import { Text } from "@astryxdesign/core/Text";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Check, CopyPlus, Film, ImageIcon, Mic, Save, Sparkles, Trash2, UserPlus, Wand2 } from "lucide-react";
import { useState } from "react";
import { type DraftScript, type RenderRequest, type SceneDraft, renderRequest } from "../../shared/schema";
import type { Choice, Engine, Options, SavedProject, SavedStoryboard } from "../api";
import {
  useCreateStoryboard,
  useDeleteStoryboard,
  useDraftScript,
  useMyModels,
  useProjectAssets,
  useReviseScript,
  useStartRender,
  useStoryboards,
  useUpdateStoryboard,
} from "../queries";
import { toast } from "../toast";
import { autoCastVoices } from "../voiceCast";
import { SceneInspector } from "./SceneInspector";
import { StagePreview } from "./StagePreview";
import { StylePreview } from "./StylePreview";
import { TimelineStrip } from "./TimelineStrip";
import { VoicePreviewButton } from "./VoicePreviewButton";

const STORE = "faceless-shorts-ui.studio";
const NARROW = "@media (max-width: 920px)";

const s = stylex.create({
  workspace: {
    display: "grid",
    gridTemplateColumns: { default: "310px minmax(0, 1fr)", [NARROW]: "minmax(0, 1fr)" },
    gap: "var(--spacing-4)",
    alignItems: "start",
  },
});

const SCENE_COUNTS = [
  { value: "auto", label: "Auto scenes" },
  ...[3, 4, 5, 6, 7, 8].map((n) => ({ value: String(n), label: `${n} scenes` })),
];

const STARTER_SCRIPT: DraftScript = {
  title: "Untitled Reel",
  niche: "custom",
  target_duration: 30,
  hook: "",
  visual_style: "",
  cast: { Narrator: "main narrator" },
  scenes: [
    { index: 1, text: "", visual_prompt: "", motion: "punch_zoom_in", speaker: "Narrator" },
  ],
  cta: "",
  tags: ["#shorts"],
};

type Step = "story" | "storyboard" | "voices" | "videos" | "export";

function reindex(scenes: SceneDraft[]): SceneDraft[] {
  return scenes.map((sc, i) => ({ ...sc, index: i + 1 }));
}

function getSpeakers(script: DraftScript): string[] {
  const names = new Set<string>();
  for (const sc of script.scenes) {
    if (sc.speaker?.trim()) names.add(sc.speaker.trim());
  }
  for (const k of Object.keys(script.cast ?? {})) {
    if (k.trim()) names.add(k.trim());
  }
  if (names.size === 0) names.add("Narrator");
  return [...names];
}

const engineChoices = (list: Engine[]) => list.map((e) => ({ value: e.value, label: e.label, description: e.description ?? undefined, disabled: !e.available }));

function initialForm(options: Options, loaded?: SavedProject | null): RenderRequest {
  let last: Partial<Record<keyof RenderRequest, unknown>> = {};
  if (loaded) {
    last = { ...(loaded.settings as Record<string, unknown>), source: "custom", script: loaded.script, projectName: loaded.projectName, reuseVisuals: true };
  } else {
    try {
      last = JSON.parse(localStorage.getItem(STORE) ?? "{}") ?? {};
    } catch {}
  }
  const d = options.defaults;
  const pick = (value: unknown, list: Choice[], fallback: string) => (list.some((c) => c.value === value) ? (value as string) : fallback);
  const usable = (value: unknown, list: Engine[], fallback: string) => pick(value, list.filter((e) => e.available), fallback);
  const language = pick(last.language, options.languages, d.language);
  const spoken = options.languages.find((l) => l.value === language);
  const ttsEngine = usable(last.ttsEngine, options.ttsEngines, d.ttsEngine);
  const voice =
    ttsEngine === "gemini"
      ? pick(last.voice, options.gemini.voices, options.gemini.defaultVoice)
      : spoken?.voices.includes(last.voice as string)
        ? (last.voice as string)
        : (spoken?.defaultVoice ?? d.voice);
  const defaultScriptEngine = options.gemini.configured ? "gemini" : usable(last.scriptEngine, options.scriptEngines, d.scriptEngine);
  return {
    source: "custom",
    topic: "",
    preset: "",
    script: (last.script as DraftScript | null | undefined) ?? STARTER_SCRIPT,
    sceneCount: null,
    tone: "",
    language,
    voice,
    speechMode: "narrator",
    otherVoice: null,
    voiceMap: typeof last.voiceMap === "object" && last.voiceMap ? (last.voiceMap as Record<string, string>) : {},
    subtitleStyle: pick(last.subtitleStyle, options.subtitleStyles, d.subtitleStyle),
    artStyle: pick(last.artStyle, options.artStyles, d.artStyle),
    transition: pick(last.transition, options.transitions, d.transition),
    effects: "none",
    vfx: "none",
    quality: pick(last.quality, options.qualities, d.quality),
    music: "none",
    speechRate: "+0%",
    musicVolume: -18,
    whoosh: false,
    voiceStyle: "",
    subtitlesEnabled: typeof last.subtitlesEnabled === "boolean" ? last.subtitlesEnabled : false,
    subtitlePosition: "auto",
    wordsPerScreen: null,
    watermark: "",
    hookTitle: "",
    customMusicFile: null,
    customVoiceoverFile: null,
    projectName: typeof last.projectName === "string" ? last.projectName : `studio-${crypto.randomUUID().slice(0, 8)}`,
    reuseVoiceover: false,
    reuseVisuals: false,
    regenerateScenes: [],
    scriptEngine: defaultScriptEngine,
    scriptModel: typeof last.scriptModel === "string" ? last.scriptModel : "",
    ttsEngine,
    imageEngine: usable(last.imageEngine, options.imageEngines, d.imageEngine),
    videoEngine: usable(last.videoEngine, options.videoEngines, d.videoEngine),
    featuring: Array.isArray(last.featuring) ? last.featuring.filter((id): id is string => typeof id === "string") : [],
    progressBar: false,
  };
}

type Props = {
  options: Options;
  busy: boolean;
  loadedProject?: SavedProject | null;
  onClearProject?: () => void;
  onSettings: () => void;
  onModels: () => void;
};

function Studio({ options, busy, loadedProject, onSettings, onModels }: Props) {
  const start = useStartRender();
  const draft = useDraftScript();
  const revise = useReviseScript();
  const storyboardsQuery = useStoryboards();
  const createSb = useCreateStoryboard();
  const updateSb = useUpdateStoryboard();
  const deleteSb = useDeleteStoryboard();
  const savedStoryboards = storyboardsQuery.data?.storyboards ?? [];
  const knownModels = useMyModels().data?.models ?? [];

  const [form, setForm] = useState<RenderRequest>(() => initialForm(options, loadedProject));
  const [step, setStep] = useState<Step>(() => (loadedProject ? "storyboard" : "story"));
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [activeStoryboard, setActiveStoryboard] = useState<SavedStoryboard | null>(null);
  const [variantLabel, setVariantLabel] = useState("");
  const [storyBrief, setStoryBrief] = useState("");
  const [sceneCount, setSceneCount] = useState("auto");
  const [feedback, setFeedback] = useState("");
  const [modelKey, setModelKey] = useState(() => {
    const models = options.scriptModels ?? [];
    const firstGemini = models.find((m) => m.engine === "gemini" && m.available);
    return firstGemini?.value ?? "auto";
  });

  const projectName = form.projectName || "studio-default";
  const assets = useProjectAssets(projectName).data;
  const script = form.script ?? STARTER_SCRIPT;
  const hasScript = script.scenes.some((sc) => sc.text.trim().length > 0);
  const safeIdx = Math.min(selectedIdx, Math.max(script.scenes.length - 1, 0));
  const currentScene = script.scenes[safeIdx];
  const currentAsset = assets?.scenes.find((a) => a.index === safeIdx + 1) ?? null;
  const currentRealDur = assets?.voice?.sceneDurations?.[safeIdx] ?? null;
  const readyVisualCount = script.scenes.filter((_, i) => assets?.scenes.some((a) => a.index === i + 1 && (a.clipUrl || a.imageUrl))).length;
  const hasVoice = Boolean(assets?.voice);
  const allVisualsReady = hasScript && readyVisualCount === script.scenes.length;
  const speakers = getSpeakers(script);
  const language = options.languages.find((l) => l.value === form.language);
  const voices = form.ttsEngine === "gemini" ? options.gemini.voices : options.voices.filter((v) => language?.voices.includes(v.value));
  const chosenModels = knownModels.length ? form.featuring.filter((id) => knownModels.some((m) => m.id === id)) : [];

  const updateForm = (patch: Partial<RenderRequest>) => {
    setForm((prev) => {
      const next = { ...prev, ...patch, source: "custom" as const };
      const { script: _s, projectName: _p, reuseVisuals: _r, reuseVoiceover: _rv, regenerateScenes: _rs, ...prefs } = next;
      localStorage.setItem(STORE, JSON.stringify(prefs));
      return next;
    });
  };

  const updateScript = (updater: (prev: DraftScript) => DraftScript) => {
    setForm((prev) => {
      const cur = prev.script ?? STARTER_SCRIPT;
      const nextScript = updater(cur);
      return { ...prev, source: "custom", script: { ...nextScript, scenes: reindex(nextScript.scenes) } };
    });
  };

  const updateScene = (idx: number, patch: Partial<SceneDraft>) => {
    updateScript((prev) => ({
      ...prev,
      scenes: prev.scenes.map((sc, i) => (i === idx ? { ...sc, ...patch } : sc)),
    }));
  };

  const moveScene = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= script.scenes.length) return;
    updateScript((prev) => {
      const next = [...prev.scenes];
      [next[idx], next[target]] = [next[target]!, next[idx]!];
      return { ...prev, scenes: next };
    });
    setSelectedIdx(target);
  };

  const duplicateScene = (idx: number) => {
    const copy = structuredClone(script.scenes[idx]!);
    updateScript((prev) => {
      const next = [...prev.scenes];
      next.splice(idx + 1, 0, copy);
      return { ...prev, scenes: next };
    });
    setSelectedIdx(idx + 1);
  };

  const removeScene = (idx: number) => {
    if (script.scenes.length <= 1) return;
    updateScript((prev) => ({ ...prev, scenes: prev.scenes.filter((_, i) => i !== idx) }));
    setSelectedIdx(Math.max(0, idx - 1));
  };

  const addScene = () => {
    const nextIdx = script.scenes.length;
    updateScript((prev) => ({
      ...prev,
      scenes: [...prev.scenes, { index: nextIdx + 1, text: "", visual_prompt: "", motion: "punch_zoom_in", speaker: speakers[0] || "Narrator" }],
    }));
    setSelectedIdx(nextIdx);
    setStep("storyboard");
  };

  const resolvedModel = () => {
    const picked = (options.scriptModels ?? []).find((m) => m.value === modelKey);
    if (!picked || picked.value === "auto") return { engine: form.scriptEngine, model: form.scriptModel || "" };
    return { engine: picked.engine, model: picked.model ?? "" };
  };

  const buildVoiceMap = (
    forSpeakers: string[],
    forCast: Record<string, string> | undefined = script.cast,
    forVoices = voices,
    preserveCurrent = true,
  ): Record<string, string> =>
    autoCastVoices(forSpeakers, forCast, forVoices, form.voice, preserveCurrent ? form.voiceMap : undefined);

  const persistStoryboard = async (asVariant: boolean, nextScript: DraftScript = script) => {
    if (!nextScript.title.trim() || !nextScript.scenes.every((sc) => sc.text.trim())) {
      toast.bad("Give the storyboard a title and spoken line for every scene before saving.");
      return null;
    }
    const { engine, model } = resolvedModel();
    try {
      if (!asVariant && activeStoryboard) {
        const res = await updateSb.mutateAsync({
          id: activeStoryboard.id,
          payload: { name: nextScript.title, variantLabel, storyBrief, language: form.language, scriptEngine: engine, scriptModel: model, script: nextScript },
        });
        setActiveStoryboard(res.storyboard);
        toast.ok("Storyboard saved");
        return res.storyboard;
      }
      const label = asVariant ? (variantLabel.trim() || `Variant ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`) : variantLabel.trim();
      const res = await createSb.mutateAsync({
        name: nextScript.title,
        parentId: asVariant ? (activeStoryboard?.parentId ?? activeStoryboard?.id ?? null) : null,
        sourceProject: projectName,
        variantLabel: label,
        storyBrief,
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        script: nextScript,
      });
      setActiveStoryboard(res.storyboard);
      setVariantLabel(res.storyboard.variantLabel);
      updateForm({ projectName: `sb-${res.storyboard.id.slice(0, 12)}` });
      toast.ok(asVariant ? `Saved variant (${res.storyboard.variantLabel}) — existing visuals carried over` : "Storyboard saved");
      return res.storyboard;
    } catch {
      return null;
    }
  };

  const handleGenerateStoryboard = async () => {
    if (storyBrief.trim().length < 3) {
      toast.bad("Describe what you want to create in a few words first.");
      return;
    }
    const { engine, model } = resolvedModel();
    try {
      const res = await draft.mutateAsync({
        source: "topic",
        topic: storyBrief.trim(),
        preset: "",
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        sceneCount: sceneCount !== "auto" ? Number(sceneCount) : null,
        tone: "",
        stickman: form.videoEngine === "stickman",
        dialogue: form.speechMode === "dialogue",
      });
      const generated = { ...res.script, scenes: reindex(res.script.scenes) };
      const saved = await createSb
        .mutateAsync({
          name: generated.title,
          storyBrief: storyBrief.trim(),
          language: form.language,
          scriptEngine: engine,
          scriptModel: model,
          script: generated,
        })
        .then((r) => r.storyboard)
        .catch(() => null);
      setActiveStoryboard(saved);
      setVariantLabel(saved?.variantLabel ?? "");
      setSelectedIdx(0);
      const nextSpeakers = getSpeakers(generated);
      const nextVoiceMap = buildVoiceMap(nextSpeakers, generated.cast, voices, false);
      updateForm({
        script: generated,
        voice: nextVoiceMap[nextSpeakers[0] ?? ""] || form.voice,
        voiceMap: nextVoiceMap,
        scriptEngine: engine,
        scriptModel: model,
        projectName: saved ? `sb-${saved.id.slice(0, 12)}` : `studio-${crypto.randomUUID().slice(0, 8)}`,
        reuseVoiceover: false,
        reuseVisuals: false,
      });
      setStep("storyboard");
      toast.ok(`Created ${generated.scenes.length} connected scenes`);
    } catch {}
  };

  const handleApplyFeedback = async () => {
    if (feedback.trim().length < 2) return;
    const { engine, model } = resolvedModel();
    try {
      const res = await revise.mutateAsync({
        script,
        feedback: feedback.trim(),
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        stickman: form.videoEngine === "stickman",
        dialogue: form.speechMode === "dialogue",
      });
      const revised = { ...res.script, scenes: reindex(res.script.scenes) };
      const revSpeakers = getSpeakers(revised);
      const revMap = buildVoiceMap(revSpeakers, revised.cast, voices, true);
      updateForm({ script: revised, voice: revMap[revSpeakers[0] ?? ""] || form.voice, voiceMap: revMap });
      setFeedback("");
      if (activeStoryboard) await persistStoryboard(false, revised);
      toast.ok("Storyboard updated from your feedback");
    } catch {}
  };

  const handleTranslateDialogue = async () => {
    const { engine, model } = resolvedModel();
    const langLabel = language?.label ?? form.language;
    try {
      const res = await revise.mutateAsync({
        script,
        feedback: `Translate ONLY the spoken dialogue (title, hook, every scene's text, and cta) naturally into ${langLabel}. Keep every scene's visual_prompt, visual_style, motion, stick, speaker names, cast keys, and scene count EXACTLY identical so all existing visuals are reused without regeneration.`,
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        stickman: form.videoEngine === "stickman",
        dialogue: form.speechMode === "dialogue",
      });
      const translated = { ...res.script, scenes: reindex(res.script.scenes) };
      const nextSpeakers = getSpeakers(translated);
      const nextMap = buildVoiceMap(nextSpeakers, translated.cast, voices, false);
      updateForm({ script: translated, voice: nextMap[nextSpeakers[0] ?? ""] || form.voice, voiceMap: nextMap });
      if (activeStoryboard) await persistStoryboard(false, translated);
      toast.ok(`Translated dialogue to ${langLabel} — existing visuals kept`);
    } catch {}
  };

  const runStage = (stage: "voice" | "visuals" | "all", opts?: { reuseVoiceover?: boolean; reuseVisuals?: boolean; regenerateScenes?: number[] }) => {
    const vMap = buildVoiceMap(speakers);
    const candidate: RenderRequest = {
      ...form,
      source: "custom",
      script,
      projectName,
      featuring: chosenModels,
      voiceMap: vMap,
      speechMode: form.speechMode === "dialogue" || speakers.length > 1 ? "dialogue" : "narrator",
      stage,
      reuseVoiceover: opts?.reuseVoiceover ?? false,
      reuseVisuals: opts?.reuseVisuals ?? false,
      regenerateScenes: opts?.regenerateScenes ?? [],
    };
    const check = renderRequest.safeParse(candidate);
    if (!check.success) {
      toast.bad(check.error.issues[0]?.message || "Add spoken text to every scene first.");
      return;
    }
    start.mutate(check.data);
  };

  const selectedSubStyle = options.subtitleStyles.find((st) => st.value === form.subtitleStyle);
  const fullModels = chosenModels.length >= options.myModels.maxFeatured;

  return (
    <VStack gap={4}>
      {/* Compact Project Bar + 5-Step Creative Workflow */}
      <Card padding={3}>
        <VStack gap={3}>
          <HStack justify="between" align="end" wrap="wrap" gap={3}>
            <div style={{ minWidth: 260, flex: "1 1 280px" }}>
              <Selector
                label="Project"
                options={savedStoryboards.map((sb) => ({
                  value: sb.id,
                  label: sb.variantLabel ? `${sb.name} — ${sb.variantLabel}` : sb.name,
                  description: `${sb.script.scenes.length} scenes`,
                }))}
                value={activeStoryboard?.id ?? null}
                hasClear
                placeholder={savedStoryboards.length ? "Switch project or variant…" : "Untitled project"}
                onChange={(id) => {
                  if (!id) {
                    setActiveStoryboard(null);
                    setVariantLabel("");
                    return;
                  }
                  const picked = savedStoryboards.find((sb) => sb.id === id);
                  if (picked) {
                    setActiveStoryboard(picked);
                    setVariantLabel(picked.variantLabel);
                    setStoryBrief(picked.storyBrief);
                    setSelectedIdx(0);
                    setStep("storyboard");
                    updateForm({
                      script: picked.script,
                      voiceMap: buildVoiceMap(getSpeakers(picked.script)),
                      language: picked.language || form.language,
                      projectName: `sb-${picked.id.slice(0, 12)}`,
                    });
                  }
                }}
              />
            </div>

            <HStack gap={2} wrap="wrap" align="center">
              <Button label="Save" size="sm" variant="secondary" icon={<Save size={14} />} isDisabled={!hasScript} isLoading={createSb.isPending || updateSb.isPending} onClick={() => persistStoryboard(false)} />
              <Button label="New variant" size="sm" variant="secondary" icon={<CopyPlus size={14} />} isDisabled={!hasScript} isLoading={createSb.isPending} onClick={() => persistStoryboard(true)} />
              {activeStoryboard && (
                <Button
                  label="Delete"
                  size="sm"
                  variant="ghost"
                  icon={<Trash2 size={14} />}
                  isLoading={deleteSb.isPending}
                  onClick={async () => {
                    await deleteSb.mutateAsync(activeStoryboard.id);
                    setActiveStoryboard(null);
                    setVariantLabel("");
                  }}
                />
              )}
            </HStack>
          </HStack>

          <SegmentedControl label="Creation steps" layout="fill" value={step} onChange={(v) => setStep(v as Step)}>
            <SegmentedControlItem value="story" label="1. Idea" />
            <SegmentedControlItem value="storyboard" label={`2. Storyboard (${script.scenes.length})`} />
            <SegmentedControlItem value="voices" label={hasVoice ? "3. Voices ✓" : "3. Voices"} />
            <SegmentedControlItem value="videos" label={allVisualsReady ? "4. Visuals ✓" : `4. Visuals (${readyVisualCount}/${script.scenes.length})`} />
            <SegmentedControlItem value="export" label="5. Export" />
          </SegmentedControl>
        </VStack>
      </Card>

      {/* Main Canvas: Left 9:16 Stage + Right Active Step Panel */}
      <div {...stylex.props(s.workspace)}>
        <StagePreview
          options={options}
          form={form}
          scene={currentScene}
          sceneIndex={safeIdx}
          totalScenes={script.scenes.length}
          sceneAsset={currentAsset}
          realDurationSec={currentRealDur}
          onSelectScene={setSelectedIdx}
        />

        <Card padding={4}>
          {/* STEP 1: BRIEF STORY INPUT */}
          {step === "story" && (
            <VStack gap={4}>
              <VStack gap={1}>
                <Text weight="medium">Describe the reel you want to create</Text>
                <Text size="sm" color="secondary">
                  Write a 4–5 line story or idea. The AI will break it into connected scenes, identify the speaking characters, and create a shared visual style.
                </Text>
              </VStack>
              <TextArea
                label="Your story"
                value={storyBrief}
                onChange={setStoryBrief}
                placeholder="e.g. A kid stays up past midnight scrolling on his phone. His mom quietly opens the door and asks why he is awake. He hides the phone under the pillow and pretends to snore. Suddenly his 6 AM exam alarm starts ringing."
                rows={5}
              />
              <SegmentedControl
                label="Who speaks in the reel?"
                layout="fill"
                value={form.speechMode || "narrator"}
                onChange={(mode) => updateForm({ speechMode: mode === "dialogue" ? "dialogue" : "narrator" })}
              >
                <SegmentedControlItem value="narrator" label="Narrator tells the story" />
                <SegmentedControlItem value="dialogue" label="Characters speak directly" />
              </SegmentedControl>
              <Grid columns={3} gap={3}>
                <Selector
                  label="Language"
                  options={options.languages}
                  value={form.language}
                  onChange={(value) => {
                    const next = options.languages.find((l) => l.value === value);
                    if (next) updateForm({ language: next.value, voice: form.ttsEngine === "gemini" || next.voices.includes(form.voice) ? form.voice : next.defaultVoice });
                  }}
                />
                <Selector
                  label="Story model"
                  options={(options.scriptModels ?? [{ value: "auto", label: "Auto", description: undefined, available: true }]).map((m) => ({
                    value: m.value,
                    label: m.label,
                    description: m.description ?? undefined,
                    disabled: !m.available,
                  }))}
                  value={modelKey}
                  onChange={(v) => v && setModelKey(v)}
                />
                <Selector label="Scenes" options={SCENE_COUNTS} value={sceneCount} onChange={(v) => v && setSceneCount(v)} />
              </Grid>
              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                {!options.gemini.configured ? (
                  <Button label="Add Gemini API key for AI story writing" variant="ghost" size="sm" onClick={onSettings} />
                ) : (
                  <span />
                )}
                <Button
                  label="Generate Storyboard"
                  variant="primary"
                  icon={<Wand2 size={15} />}
                  isDisabled={storyBrief.trim().length < 3}
                  isLoading={draft.isPending || createSb.isPending}
                  onClick={handleGenerateStoryboard}
                />
              </HStack>
            </VStack>
          )}

          {/* STEP 2: STORYBOARD & FEEDBACK LOOP */}
          {step === "storyboard" && (
            <VStack gap={4}>
              <Grid columns={2} gap={3}>
                <TextInput label="Reel title" value={script.title} onChange={(title) => updateScript((prev) => ({ ...prev, title }))} />
                <TextInput label="Variant label (optional)" value={variantLabel} onChange={setVariantLabel} placeholder="e.g. Funny cut" />
              </Grid>

              <Card padding={3}>
                <VStack gap={2}>
                  <Text size="sm" weight="medium">
                    Refine storyboard with AI feedback
                  </Text>
                  <HStack gap={2} align="end">
                    <div style={{ flex: 1 }}>
                      <TextInput
                        label="Feedback"
                        isLabelHidden
                        value={feedback}
                        onChange={setFeedback}
                        placeholder="e.g. Make scene 3 funnier, add a reaction from Mom, shorten the opening..."
                      />
                    </div>
                    <Button
                      label="Apply feedback"
                      size="sm"
                      variant="secondary"
                      icon={<Wand2 size={14} />}
                      isDisabled={feedback.trim().length < 2 || revise.isPending}
                      isLoading={revise.isPending}
                      onClick={handleApplyFeedback}
                    />
                  </HStack>
                </VStack>
              </Card>

              {currentScene && (
                <SceneInspector
                  options={options}
                  scene={currentScene}
                  sceneIndex={safeIdx}
                  defaultVideoEngine={form.videoEngine}
                  hasGeneratedVisual={Boolean(currentAsset?.clipUrl || currentAsset?.imageUrl)}
                  busy={busy || start.isPending}
                  onChange={(patch) => updateScene(safeIdx, patch)}
                  onRegenerateNow={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: true, regenerateScenes: [safeIdx + 1] })}
                />
              )}

              <HStack justify="end">
                <Button label="Next: Cast Voices →" variant="primary" isDisabled={!hasScript} onClick={() => setStep("voices")} />
              </HStack>
            </VStack>
          )}

          {/* STEP 3: CHARACTER VOICES */}
          {step === "voices" && (
            <VStack gap={4}>
              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                <VStack gap={1}>
                  <Text weight="medium">Voices for your scenes</Text>
                  <Text size="sm" color="secondary">
                    Voices are auto-cast by character gender, age, and role. Preview or adjust any voice before generating.
                  </Text>
                </VStack>
                <HStack gap={2}>
                  <Button
                    label={`Translate dialogue to ${language?.label ?? form.language}`}
                    variant="secondary"
                    size="sm"
                    icon={<Sparkles size={14} />}
                    isDisabled={!hasScript || revise.isPending}
                    isLoading={revise.isPending}
                    onClick={handleTranslateDialogue}
                  />
                  <Button
                    label="Auto-cast voices"
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      const castMap = buildVoiceMap(speakers, script.cast, voices, false);
                      updateForm({ voiceMap: castMap, voice: castMap[speakers[0] ?? ""] || form.voice });
                      toast.ok("Auto-cast voices by character profile");
                    }}
                  />
                </HStack>
              </HStack>

              <Grid columns={2} gap={3}>
                <Selector
                  label="Voice provider"
                  options={engineChoices(options.ttsEngines)}
                  value={form.ttsEngine}
                  onChange={(value) => {
                    if (!value) return;
                    const nextVoices = value === "gemini" ? options.gemini.voices : options.voices.filter((v) => language?.voices.includes(v.value));
                    const nextDefault = value === "gemini" ? options.gemini.defaultVoice : (language?.defaultVoice ?? options.defaults.voice);
                    const nextMap = autoCastVoices(speakers, script.cast, nextVoices, nextDefault);
                    updateForm({ ttsEngine: value, voice: nextMap[speakers[0] ?? ""] || nextDefault, voiceMap: nextMap });
                  }}
                />
                <Selector
                  label="Language"
                  options={options.languages}
                  value={form.language}
                  onChange={(value) => {
                    const next = options.languages.find((l) => l.value === value);
                    if (!next) return;
                    const nextVoices = form.ttsEngine === "gemini" ? options.gemini.voices : options.voices.filter((v) => next.voices.includes(v.value));
                    const nextDefault = form.ttsEngine === "gemini" ? form.voice : next.defaultVoice;
                    const nextMap = autoCastVoices(speakers, script.cast, nextVoices, nextDefault);
                    updateForm({ language: next.value, voice: nextMap[speakers[0] ?? ""] || nextDefault, voiceMap: nextMap });
                  }}
                />
              </Grid>

              <VStack gap={2}>
                {speakers.map((speaker, idx) => {
                  const chosen = buildVoiceMap(speakers)[speaker] || form.voice;
                  const roleHint = script.cast?.[speaker];
                  return (
                    <HStack key={speaker} gap={2} align="end">
                      <div style={{ flex: 1 }}>
                        <Selector
                          label={roleHint ? `${speaker} (${roleHint})` : speaker}
                          options={voices}
                          value={chosen}
                          onChange={(val) => {
                            if (!val) return;
                            const nextMap = { ...buildVoiceMap(speakers), [speaker]: val };
                            updateForm({ voiceMap: nextMap, ...(idx === 0 ? { voice: val } : {}) });
                          }}
                        />
                      </div>
                      <VoicePreviewButton engine={form.ttsEngine} voice={chosen} language={form.language} />
                    </HStack>
                  );
                })}
              </VStack>

              {assets?.voice?.url && (
                <Card padding={3}>
                  <VStack gap={2}>
                    <HStack justify="between" align="center">
                      <Text size="sm" weight="medium">
                        Generated voice track ({assets.voice.durationSec.toFixed(1)}s)
                      </Text>
                      <Badge label="Ready" variant="success" />
                    </HStack>
                    <audio key={assets.voice.url} src={assets.voice.url} controls style={{ width: "100%", height: 34 }} />
                  </VStack>
                </Card>
              )}

              <HStack justify="between" wrap="wrap" gap={2}>
                <Button
                  label={hasVoice ? "Regenerate Voices" : "Generate Voices"}
                  variant={hasVoice ? "secondary" : "primary"}
                  icon={hasVoice ? <Check size={15} /> : <Mic size={15} />}
                  isDisabled={!hasScript || busy || start.isPending}
                  onClick={() => runStage("voice")}
                />
                <Button label="Next: Scene Videos →" variant={hasVoice ? "primary" : "secondary"} isDisabled={!hasScript} onClick={() => setStep("videos")} />
              </HStack>
            </VStack>
          )}

          {/* STEP 4: CONNECTED SCENE VIDEOS */}
          {step === "videos" && (
            <VStack gap={4}>
              <VStack gap={1}>
                <Text weight="medium">Connected scene visuals &amp; videos</Text>
                <Text size="sm" color="secondary">
                  The shared visual style below is carried into every scene so all clips look connected and flow into one cohesive reel.
                </Text>
              </VStack>

              <TextArea
                label="Visual style guide"
                value={script.visual_style || ""}
                onChange={(visual_style) => updateScript((prev) => ({ ...prev, visual_style }))}
                placeholder="e.g. Cozy late-night bedroom lit by warm lamp and blue phone screen, consistent animated style, Kid in red hoodie, Mom in glasses"
                rows={2}
              />

              <Grid columns={2} gap={3}>
                <Selector label="Scene animation style" options={engineChoices(options.videoEngines)} value={form.videoEngine} onChange={(v) => v && updateForm({ videoEngine: v })} />
                <Selector label="Image generator" options={engineChoices(options.imageEngines)} value={form.imageEngine} onChange={(v) => v && updateForm({ imageEngine: v })} />
              </Grid>

              {knownModels.length > 0 ? (
                <MultiSelector
                  label="Consistent character models (optional)"
                  isOptional
                  options={knownModels.map((m) => ({
                    value: m.id,
                    label: m.name,
                    disabled: fullModels && !chosenModels.includes(m.id),
                  }))}
                  value={chosenModels}
                  onChange={(featuring) => updateForm({ featuring })}
                  placeholder="None"
                  triggerDisplay="badges"
                  hasClear
                />
              ) : (
                <HStack>
                  <Button label="Add a character photo model" icon={<UserPlus size={14} />} size="sm" variant="ghost" onClick={onModels} />
                </HStack>
              )}

              {currentScene && (
                <SceneInspector
                  options={options}
                  scene={currentScene}
                  sceneIndex={safeIdx}
                  defaultVideoEngine={form.videoEngine}
                  hasGeneratedVisual={Boolean(currentAsset?.clipUrl || currentAsset?.imageUrl)}
                  busy={busy || start.isPending}
                  showVisualControls
                  onChange={(patch) => updateScene(safeIdx, patch)}
                  onRegenerateNow={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: true, regenerateScenes: [safeIdx + 1] })}
                />
              )}

              <HStack justify="between" wrap="wrap" gap={2}>
                <HStack gap={2} wrap="wrap">
                  <Button
                    label={
                      readyVisualCount > 0
                        ? `Update Changed / Missing (${readyVisualCount}/${script.scenes.length} ready)`
                        : `Generate All Scene Videos (0/${script.scenes.length})`
                    }
                    variant={allVisualsReady ? "secondary" : "primary"}
                    icon={allVisualsReady ? <Check size={15} /> : <ImageIcon size={15} />}
                    isDisabled={!hasScript || busy || start.isPending}
                    onClick={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: readyVisualCount > 0 })}
                  />
                  {readyVisualCount > 0 && (
                    <Button
                      label="Regenerate All"
                      variant="ghost"
                      size="sm"
                      isDisabled={!hasScript || busy || start.isPending}
                      onClick={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: false })}
                    />
                  )}
                </HStack>
                <Button label="Next: Subtitles & Export →" variant={allVisualsReady ? "primary" : "secondary"} isDisabled={!hasScript} onClick={() => setStep("export")} />
              </HStack>
            </VStack>
          )}

          {/* STEP 5: OPTIONAL SUBTITLES & FINAL EXPORT */}
          {step === "export" && (
            <VStack gap={4}>
              <VStack gap={1}>
                <Text weight="medium">Subtitles &amp; Final Reel Export</Text>
                <Text size="sm" color="secondary">
                  Choose whether to burn subtitles into the reel, then assemble the final video from your reviewed voices and scene clips.
                </Text>
              </VStack>

              <Switch
                label="Add subtitles to the reel"
                value={Boolean(form.subtitlesEnabled)}
                onChange={(subtitlesEnabled) => updateForm({ subtitlesEnabled })}
                labelPosition="start"
                labelSpacing="spread"
                width="100%"
              />

              {form.subtitlesEnabled && (
                <VStack gap={2}>
                  <Grid columns={2} gap={3}>
                    <Selector label="Subtitle style" options={options.subtitleStyles} value={form.subtitleStyle} onChange={(v) => v && updateForm({ subtitleStyle: v })} />
                    <Selector label="Position" options={options.subtitlePositions ?? []} value={form.subtitlePosition || "auto"} onChange={(v) => v && updateForm({ subtitlePosition: v })} />
                  </Grid>
                  <StylePreview
                    styleChoice={selectedSubStyle}
                    enabled={true}
                    position={form.subtitlePosition || "auto"}
                    wordsPerScreen={form.wordsPerScreen ?? null}
                  />
                </VStack>
              )}

              <Grid columns={2} gap={3}>
                <Selector label="Scene transition" options={options.transitions} value={form.transition} onChange={(v) => v && updateForm({ transition: v })} />
                <Selector label="Quality" options={options.qualities} value={form.quality} onChange={(v) => v && updateForm({ quality: v })} />
              </Grid>

              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                <HStack gap={2}>
                  <Badge label={hasVoice ? "Voices ready" : "Voices will generate"} variant={hasVoice ? "success" : "neutral"} />
                  <Badge label={allVisualsReady ? "All scenes ready" : `${readyVisualCount}/${script.scenes.length} scenes ready`} variant={allVisualsReady ? "success" : "neutral"} />
                </HStack>
                <HStack gap={2}>
                  <Button
                    label={hasVoice && allVisualsReady ? "Export Final Reel (~5s)" : "Generate & Export Reel"}
                    variant="primary"
                    icon={hasVoice && allVisualsReady ? <Film size={16} /> : <Sparkles size={16} />}
                    isDisabled={!hasScript || busy || start.isPending}
                    isLoading={start.isPending}
                    onClick={() => runStage("all", { reuseVoiceover: hasVoice, reuseVisuals: readyVisualCount > 0 })}
                  />
                </HStack>
              </HStack>
            </VStack>
          )}
        </Card>
      </div>

      {/* Bottom Visual Timeline Strip */}
      <TimelineStrip
        scenes={script.scenes}
        selectedIndex={safeIdx}
        form={form}
        assets={assets}
        hasSavedProject={Boolean(assets?.scenes.length)}
        regenerateScenes={[]}
        onSelect={(idx) => {
          setSelectedIdx(idx);
          if (step === "story" || step === "export") setStep("storyboard");
        }}
        onMove={moveScene}
        onDuplicate={duplicateScene}
        onRemove={removeScene}
        onAdd={addScene}
        onOpenReelSettings={() => setStep("voices")}
      />
    </VStack>
  );
}

export function TimelineStudio({ options, ...rest }: Omit<Props, "options"> & { options: Options | undefined }) {
  return options ? <Studio options={options} {...rest} /> : <Skeleton height={620} />;
}
