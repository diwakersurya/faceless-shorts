import { AlertDialog } from "@astryxdesign/core/AlertDialog";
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
import { Check, CopyPlus, Film, ImageIcon, Mic, Pencil, Plus, Save, Sparkles, Trash2, UserPlus, Wand2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { type DraftScript, type RenderRequest, type SceneDraft, renderRequest } from "../../shared/schema";
import type { Choice, Engine, MyModel, Options, SavedProject, SavedStoryboard } from "../api";
import {
  useCreateStoryboard,
  useDeleteStoryboard,
  useDraftScript,
  useMyModels,
  useProjectAssets,
  useRenderPlan,
  useReviseScript,
  useStartRender,
  useStoryboards,
  useUpdateStoryboard,
} from "../queries";
import { toast } from "../toast";
import { FLOW_CONFIGS, type FlowId, filterFlowEngines, getFlowConfig, pickAllowedEngine } from "../flowConfig";
import { parseStoryboardParam, parseStudioStep, studioPath } from "../route";
import { nextUntitledName } from "../untitled";
import { autoCastVoices } from "../voiceCast";
import { ManualGeminiStudio } from "./ManualGeminiStudio";
import { ModelLogsButton } from "./ModelTaskLogsModal";
import { RenderPlanPanel } from "./RenderPlanPanel";
import { SceneInspector } from "./SceneInspector";
import { StagePreview } from "./StagePreview";
import { StoryAssetsPanel } from "./StoryAssetsPanel";
import { StylePreview } from "./StylePreview";
import { TimelineStrip } from "./TimelineStrip";
import { type CarryForwardOptions, VariantDialog } from "./VariantDialog";
import { VoicePreviewButton } from "./VoicePreviewButton";

const STORE = "faceless-shorts-ui.studio";
const NARROW = "@media (max-width: 920px)";

const s = stylex.create({
  stickyTimeline: {
    position: "sticky",
    top: 8,
    zIndex: 20,
    borderRadius: "var(--radius-card)",
    boxShadow: "0 4px 18px rgba(0, 0, 0, 0.12)",
  },
  workspace: {
    display: "grid",
    gridTemplateColumns: { default: "310px minmax(0, 1fr)", [NARROW]: "minmax(0, 1fr)" },
    gap: "var(--spacing-4)",
    alignItems: "start",
  },
  stepDot: {
    width: 28,
    height: 28,
    borderRadius: 8,
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  dotVermilion: { backgroundColor: "var(--studio-vermilion-soft)", color: "var(--studio-vermilion)" },
  dotSky: { backgroundColor: "var(--studio-sky-soft)", color: "var(--studio-sky)" },
  dotEmerald: { backgroundColor: "var(--studio-emerald-soft)", color: "var(--studio-emerald)" },
  dotAmber: { backgroundColor: "var(--studio-amber-soft)", color: "var(--studio-amber)" },
});

const SCENE_COUNTS = [
  { value: "auto", label: "Auto scenes" },
  ...[3, 4, 5, 6, 7, 8].map((n) => ({ value: String(n), label: `${n} scenes` })),
];

const STARTER_SCRIPT: DraftScript = {
  title: "", // filled with the next "Untitled N" when shown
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

function getSpeakers(script: DraftScript, speechMode?: string): string[] {
  if (speechMode === "narrator") return ["Narrator"];
  const sceneSpeakers = new Set<string>();
  for (const sc of script.scenes) {
    if (sc.speaker?.trim()) sceneSpeakers.add(sc.speaker.trim());
  }
  if (sceneSpeakers.size > 0) return [...sceneSpeakers];
  const castSpeakers = new Set<string>();
  for (const k of Object.keys(script.cast ?? {})) {
    if (k.trim()) castSpeakers.add(k.trim());
  }
  if (castSpeakers.size === 0) castSpeakers.add("Narrator");
  return [...castSpeakers];
}

const engineChoices = (list: Engine[]) => list.map((e) => ({ value: e.value, label: e.label, description: e.description ?? undefined, disabled: !e.available }));

function initialForm(options: Options, loaded?: SavedProject | null, initialModel?: MyModel | null): RenderRequest {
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
  const ttsEngine = usable(last.ttsEngine, options.ttsEngines, options.macos?.available ? "macos" : d.ttsEngine);
  const voice =
    ttsEngine === "gemini"
      ? pick(last.voice, options.gemini.voices, options.gemini.defaultVoice)
      : ttsEngine === "macos"
        ? pick(last.voice, options.macos?.voices ?? [], options.macos?.defaultVoice ?? "Samantha")
        : spoken?.voices.includes(last.voice as string)
          ? (last.voice as string)
          : (spoken?.defaultVoice ?? d.voice);
  const defaultScriptEngine = "agy";
  return {
    source: "custom",
    topic: "",
    preset: "",
    script: (last.script as DraftScript | null | undefined) ?? STARTER_SCRIPT,
    sceneCount: null,
    tone: "",
    language,
    voice,
    speechMode: last.speechMode === "narrator" ? "narrator" : "dialogue",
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
    videoEngine: usable(last.videoEngine, options.videoEngines, "stickman"),
    featuring: initialModel
      ? [initialModel.id]
      : Array.isArray(last.featuring)
        ? last.featuring.filter((id): id is string => typeof id === "string")
        : [],
    progressBar: false,
  };
}

type Props = {
  options: Options;
  busy: boolean;
  activeFlow?: FlowId;
  onFlowChange?: (flow: FlowId) => void;
  loadedProject?: SavedProject | null;
  initialModel?: MyModel | null;
  onClearProject?: () => void;
  onSettings: () => void;
  onModels: () => void;
};

function Studio({ options, busy, activeFlow, onFlowChange, loadedProject, initialModel, onClearProject, onSettings, onModels }: Props) {
  const start = useStartRender();
  const draft = useDraftScript();
  const revise = useReviseScript();
  const storyboardsQuery = useStoryboards();
  const createSb = useCreateStoryboard();
  const updateSb = useUpdateStoryboard();
  const deleteSb = useDeleteStoryboard();
  const savedStoryboards = storyboardsQuery.data?.storyboards ?? [];
  const knownModels = useMyModels().data?.models ?? [];

  const { step: rawStep } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const routeStoryboardId = parseStoryboardParam(searchParams.get("storyboard"));
  const [form, setForm] = useState<RenderRequest>(() => initialForm(options, loadedProject, initialModel));
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [activeStoryboard, setActiveStoryboard] = useState<SavedStoryboard | null>(null);
  const [lastSyncedRouteSbId, setLastSyncedRouteSbId] = useState<string | null>(null);
  const [lastPropFlow, setLastPropFlow] = useState<FlowId | undefined>(activeFlow);
  const step: Step = parseStudioStep(rawStep);
  const setStep = (next: Step, sbId?: string | null) => {
    navigate(studioPath(next, sbId !== undefined ? sbId : (activeStoryboard?.id ?? routeStoryboardId)));
  };
  const [variantLabel, setVariantLabel] = useState("");
  const [storyBrief, setStoryBrief] = useState("");
  const [sceneCount, setSceneCount] = useState("auto");
  const [feedback, setFeedback] = useState("");
  const [forceReuseVisuals, setForceReuseVisuals] = useState(false);
  const [confirmDeleteSb, setConfirmDeleteSb] = useState(false);
  const [variantModal, setVariantModal] = useState<"create" | "rename" | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<{
    stage: "visuals" | "all";
    opts: { reuseVoiceover?: boolean; reuseVisuals?: boolean; forceReuseVisuals?: boolean; regenerateScenes?: number[] };
    title: string;
    description: string;
  } | null>(null);
  const [modelKey, setModelKey] = useState(() => {
    const models = options.scriptModels ?? [];
    const firstGemini = models.find((m) => m.engine === "gemini" && m.available);
    return firstGemini?.value ?? "auto";
  });

  const projectName = form.projectName || "studio-default";
  const assets = useProjectAssets(projectName).data;
  const untitledName = nextUntitledName(savedStoryboards.map((sb) => sb.name));
  const rawScript = form.script ?? STARTER_SCRIPT;
  const script = rawScript.title.trim() ? rawScript : { ...rawScript, title: untitledName };
  const hasScript = script.scenes.some((sc) => sc.text.trim().length > 0);
  const safeIdx = Math.min(selectedIdx, Math.max(script.scenes.length - 1, 0));
  const currentScene = script.scenes[safeIdx];
  const currentAsset = assets?.scenes.find((a) => a.index === safeIdx + 1) ?? null;
  const currentRealDur = assets?.voice?.sceneDurations?.[safeIdx] ?? null;
  const readyVisualCount = script.scenes.filter((_, i) => assets?.scenes.some((a) => a.index === i + 1 && (a.clipUrl || a.imageUrl))).length;
  const hasVoice = Boolean(assets?.voice);
  const allVisualsReady = hasScript && readyVisualCount === script.scenes.length;
  const speakers = getSpeakers(script, form.speechMode);
  const language = options.languages.find((l) => l.value === form.language);
  const macosVoices = options.macos?.voices ?? [];
  const voicesForProvider = (engine: string, langCode: string) => {
    if (engine === "gemini") return options.gemini.voices;
    if (engine === "macos") {
      const langMatches = macosVoices.filter((v) => !v.language || v.language === langCode);
      return langMatches.length ? langMatches : macosVoices;
    }
    const langObj = options.languages.find((l) => l.value === langCode);
    return options.voices.filter((v) => langObj?.voices.includes(v.value));
  };
  const voices = voicesForProvider(form.ttsEngine, form.language);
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
  ): Record<string, string> => {
    const base = autoCastVoices(forSpeakers, forCast, forVoices, form.voice, preserveCurrent ? form.voiceMap : undefined);
    const validVoiceIds = new Set(forVoices.map((v) => v.value));
    for (const sp of forSpeakers) {
      if (preserveCurrent && form.voiceMap?.[sp]) continue;
      const matched = knownModels.find(
        (m) => chosenModels.includes(m.id) && m.defaultVoice && m.name.toLowerCase() === sp.trim().toLowerCase(),
      );
      if (matched?.defaultVoice && validVoiceIds.has(matched.defaultVoice)) {
        base[sp] = matched.defaultVoice;
      }
    }
    return base;
  };

  const flow = getFlowConfig(form.videoEngine);
  const computeFlowPatch = (targetId: FlowId): Partial<RenderRequest> => {
    const cfg = FLOW_CONFIGS[targetId];
    const nextVideo = pickAllowedEngine(form.videoEngine, options.videoEngines, cfg.allowedVideoEngines, cfg.defaults.videoEngine);
    const nextImage =
      cfg.allowedImageEngines.length > 0
        ? pickAllowedEngine(form.imageEngine, options.imageEngines, cfg.allowedImageEngines, cfg.defaults.imageEngine)
        : form.imageEngine;
    const nextTts = pickAllowedEngine(form.ttsEngine, options.ttsEngines, cfg.allowedTtsEngines, cfg.defaults.ttsEngine);

    const patch: Partial<RenderRequest> = {
      videoEngine: nextVideo,
      imageEngine: nextImage,
      ttsEngine: nextTts,
      speechMode: cfg.defaults.speechMode,
      ...(cfg.defaults.useVideoAudio !== undefined ? { useVideoAudio: cfg.defaults.useVideoAudio } : {}),
    };

    if (nextTts !== form.ttsEngine) {
      const nextVoices = voicesForProvider(nextTts, form.language);
      const nextDefault =
        nextTts === "gemini"
          ? options.gemini.defaultVoice
          : nextTts === "macos"
            ? (nextVoices[0]?.value ?? options.macos?.defaultVoice ?? "Samantha")
            : (language?.defaultVoice ?? options.defaults.voice);
      const nextMap = autoCastVoices(speakers, script.cast, nextVoices, nextDefault);
      patch.voice = nextMap[speakers[0] ?? ""] || nextDefault;
      patch.voiceMap = nextMap;
    }
    return patch;
  };

  // A new project starts in the given flow with the next free "Untitled N" name.
  // clearParent=false when called while rendering (the parent already cleared its loaded project).
  const startNewProject = (targetFlow: FlowId, clearParent = true) => {
    const cfg = FLOW_CONFIGS[targetFlow];
    setActiveStoryboard(null);
    setStoryBrief("");
    setVariantLabel("");
    setFeedback("");
    setSelectedIdx(0);
    if (clearParent) onClearProject?.();
    updateForm({
      ...computeFlowPatch(targetFlow),
      script: { ...STARTER_SCRIPT, title: untitledName },
      projectName: `studio-${crypto.randomUUID().slice(0, 8)}`,
      videoEngine: cfg.defaults.videoEngine,
      speechMode: cfg.defaults.speechMode,
      voiceMap: {},
      featuring: [],
      reuseVoiceover: false,
      reuseVisuals: false,
    });
  };

  // Opening a project switches the studio to that project's flow and restores its own voice mode.
  const openStoryboard = (picked: SavedStoryboard) => {
    setActiveStoryboard(picked);
    setVariantLabel(picked.variantLabel);
    setStoryBrief(picked.storyBrief);
    setSelectedIdx(0);
    const flowPatch = picked.flow !== flow.id ? computeFlowPatch(picked.flow) : {};
    updateForm({
      ...flowPatch,
      speechMode: picked.speechMode ?? flowPatch.speechMode ?? form.speechMode,
      script: picked.script,
      voiceMap: flowPatch.voiceMap ?? buildVoiceMap(getSpeakers(picked.script)),
      language: picked.language || form.language,
      projectName: `sb-${picked.id.slice(0, 12)}`,
    });
  };

  // Flow changed from the side nav: a project belongs to one flow, so a project from another flow is
  // closed and a new one started; an unsaved draft just gets the new flow's engines.
  if (activeFlow && activeFlow !== lastPropFlow) {
    setLastPropFlow(activeFlow);
    if (activeStoryboard && activeStoryboard.flow !== activeFlow) {
      startNewProject(activeFlow, false);
    } else if (activeFlow !== flow.id) {
      const patch = computeFlowPatch(activeFlow);
      setForm((prev) => ({ ...prev, ...patch, source: "custom" as const }));
    }
  }

  // Restore saved storyboard from ?storyboard=<id> ONLY when the URL itself points to a storyboard
  // different from both the last synced URL param and the currently active storyboard.
  if (routeStoryboardId !== lastSyncedRouteSbId && !loadedProject && savedStoryboards.length > 0) {
    setLastSyncedRouteSbId(routeStoryboardId);
    if (routeStoryboardId && routeStoryboardId !== activeStoryboard?.id) {
      const picked = savedStoryboards.find((sb) => sb.id === routeStoryboardId);
      if (picked) openStoryboard(picked);
    }
  }

  // Live-sync clips attached externally by the Watch-Folder Auto-Importer or Connector API.
  const latestActiveSb = activeStoryboard ? savedStoryboards.find((sb) => sb.id === activeStoryboard.id) : null;
  if (latestActiveSb && latestActiveSb.updatedAt !== activeStoryboard?.updatedAt) {
    setActiveStoryboard(latestActiveSb);
    const hasMediaChange = latestActiveSb.script.scenes.some(
      (sc, i) => (sc.media_path ?? null) !== (script.scenes[i]?.media_path ?? null),
    );
    if (hasMediaChange && latestActiveSb.script.scenes.length === script.scenes.length) {
      updateScript((prev) => ({
        ...prev,
        scenes: prev.scenes.map((sc, i) => ({
          ...sc,
          media_path: latestActiveSb.script.scenes[i]?.media_path ?? sc.media_path,
        })),
      }));
    }
  }

  const persistStoryboard = async (asVariant: boolean, nextScript: DraftScript = script) => {
    if (!nextScript.title.trim() || !nextScript.scenes.every((sc) => sc.text.trim())) {
      toast.bad("Give the project a title and spoken line for every scene before saving.");
      return null;
    }
    const { engine, model } = resolvedModel();
    try {
      if (!asVariant && activeStoryboard) {
        const res = await updateSb.mutateAsync({
          id: activeStoryboard.id,
          payload: { name: nextScript.title, speechMode: form.speechMode, variantLabel, storyBrief, language: form.language, scriptEngine: engine, scriptModel: model, script: nextScript },
        });
        setActiveStoryboard(res.storyboard);
        updateForm({ script: nextScript });
        toast.ok("Project saved");
        return res.storyboard;
      }
      const label = asVariant ? (variantLabel.trim() || `Variant ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`) : variantLabel.trim();
      const res = await createSb.mutateAsync({
        name: nextScript.title,
        flow: flow.id,
        speechMode: form.speechMode,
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
      onClearProject?.();
      updateForm({ script: nextScript, projectName: `sb-${res.storyboard.id.slice(0, 12)}` });
      navigate(studioPath(step, res.storyboard.id), { replace: true });
      toast.ok(asVariant ? `Saved variant (${res.storyboard.variantLabel}) — existing visuals carried over` : "Project saved");
      return res.storyboard;
    } catch {
      return null;
    }
  };

  const handleCreateVariant = async (data: { name: string; variantLabel: string; flow: FlowId; carryForward: CarryForwardOptions }) => {
    if (!script.scenes.every((sc) => sc.text.trim())) {
      toast.bad("Add spoken dialogue for every scene before creating a variant.");
      return;
    }
    const { engine, model } = resolvedModel();
    const nextScript: DraftScript = {
      ...script,
      title: data.name,
      scenes: data.carryForward.visuals
        ? script.scenes
        : script.scenes.map((sc) => ({ ...sc, media_path: null })),
    };
    try {
      const res = await createSb.mutateAsync({
        name: data.name,
        flow: data.flow,
        speechMode: form.speechMode,
        parentId: activeStoryboard?.parentId ?? activeStoryboard?.id ?? null,
        sourceProject: projectName,
        variantLabel: data.variantLabel,
        storyBrief,
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        carryForward: data.carryForward,
        script: nextScript,
      });
      setActiveStoryboard(res.storyboard);
      setVariantLabel(res.storyboard.variantLabel);
      onClearProject?.();
      updateForm({
        ...(data.flow !== flow.id ? computeFlowPatch(data.flow) : {}),
        speechMode: form.speechMode,
        script: nextScript,
        projectName: `sb-${res.storyboard.id.slice(0, 12)}`,
        ...(!data.carryForward.subtitles
          ? {
              subtitlesEnabled: false,
              subtitleStyle: options.defaults.subtitleStyle,
              subtitlePosition: "auto",
              wordsPerScreen: null,
            }
          : {}),
      });
      if (data.flow !== flow.id) onFlowChange?.(data.flow);
      navigate(studioPath(step, res.storyboard.id), { replace: true });
      setVariantModal(null);
      const carried = [
        data.carryForward.visuals && "visuals",
        data.carryForward.audio && "audio",
        data.carryForward.subtitles && "subtitles",
      ].filter(Boolean);
      toast.ok(
        carried.length > 0
          ? `Created copy "${res.storyboard.variantLabel}" (carried over: ${carried.join(", ")})`
          : `Created fresh copy "${res.storyboard.variantLabel}"`,
      );
    } catch {}
  };

  const handleRenameVariant = async (data: { name: string; variantLabel: string }) => {
    if (!activeStoryboard) return;
    const nextScript: DraftScript = { ...script, title: data.name };
    try {
      const res = await updateSb.mutateAsync({
        id: activeStoryboard.id,
        payload: {
          name: data.name,
          variantLabel: data.variantLabel,
          script: nextScript,
        },
      });
      setActiveStoryboard(res.storyboard);
      setVariantLabel(res.storyboard.variantLabel);
      updateForm({ script: nextScript });
      setVariantModal(null);
      toast.ok(
        res.storyboard.variantLabel
          ? `Renamed to "${res.storyboard.name} — ${res.storyboard.variantLabel}"`
          : `Renamed to "${res.storyboard.name}"`,
      );
    } catch {}
  };

  const handleGenerateStoryboard = async () => {
    if (storyBrief.trim().length < 3) {
      toast.bad("Describe what you want to create in a few words first.");
      return;
    }
    try {
      const res = await draft.mutateAsync({
        source: "topic",
        topic: storyBrief.trim(),
        preset: "",
        flow: flow.id,
        language: form.language,
        scriptEngine: "agy",
        scriptModel: "",
        sceneCount: sceneCount !== "auto" ? Number(sceneCount) : null,
        tone: "",
        stickman: flow.id === "stickman",
        dialogue: form.speechMode === "dialogue",
        featuring: chosenModels,
      });
      const generated = { ...res.script, scenes: reindex(res.script.scenes) };
      // If the user is already inside a variant, update that variant in place rather than spawning an orphan storyboard.
      const saved =
        activeStoryboard && activeStoryboard.variantLabel
          ? await updateSb
              .mutateAsync({
                id: activeStoryboard.id,
                payload: {
                  name: generated.title,
                  flow: flow.id,
                  speechMode: form.speechMode,
                  variantLabel: activeStoryboard.variantLabel,
                  storyBrief: storyBrief.trim(),
                  language: form.language,
                  scriptEngine: "agy",
                  scriptModel: "",
                  script: generated,
                },
              })
              .then((r) => r.storyboard)
              .catch(() => activeStoryboard)
          : await createSb
              .mutateAsync({
                name: generated.title,
                flow: flow.id,
                speechMode: form.speechMode,
                storyBrief: storyBrief.trim(),
                language: form.language,
                scriptEngine: "agy",
                scriptModel: "",
                script: generated,
              })
              .then((r) => r.storyboard)
              .catch(() => null);
      setActiveStoryboard(saved);
      setVariantLabel(saved?.variantLabel ?? "");
      onClearProject?.();
      setSelectedIdx(0);
      const nextSpeakers = getSpeakers(generated);
      const nextVoiceMap = buildVoiceMap(nextSpeakers, generated.cast, voices, false);
      updateForm({
        script: generated,
        voice: nextVoiceMap[nextSpeakers[0] ?? ""] || form.voice,
        voiceMap: nextVoiceMap,
        scriptEngine: "agy",
        scriptModel: "",
        projectName: saved ? `sb-${saved.id.slice(0, 12)}` : `studio-${crypto.randomUUID().slice(0, 8)}`,
        reuseVoiceover: false,
        reuseVisuals: false,
      });
      toast.ok(`Script ready (${generated.scenes.length} scenes) — review below or continue to Storyboard`);
    } catch {}
  };

  const handleApplyFeedback = async () => {
    if (feedback.trim().length < 2) return;
    const { engine, model } = resolvedModel();
    try {
      const res = await revise.mutateAsync({
        script,
        feedback: feedback.trim(),
        flow: flow.id,
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        stickman: flow.id === "stickman",
        dialogue: form.speechMode === "dialogue",
        featuring: chosenModels,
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
        feedback: `Translate ONLY the spoken dialogue (title, hook, every scene's text, and cta) naturally into ${langLabel}. Keep the exact same number of scenes (${script.scenes.length}) in the exact same order. Do not alter visual_prompt, visual_style, speaker, or cast keys.`,
        language: form.language,
        scriptEngine: engine,
        scriptModel: model,
        stickman: form.videoEngine === "stickman",
        dialogue: form.speechMode === "dialogue",
        featuring: chosenModels,
      });
      // Lock all visual fields verbatim from the original script so existing scene videos/images are guaranteed to be reused.
      const mergedScenes = script.scenes.map((orig, i) => {
        const tr = res.script.scenes[i];
        return {
          ...orig,
          text: tr?.text?.trim() ? tr.text : orig.text,
          headline: tr?.headline ?? orig.headline,
        };
      });
      const translated: DraftScript = {
        ...script,
        title: res.script.title?.trim() ? res.script.title : script.title,
        hook: res.script.hook ?? script.hook,
        cta: res.script.cta ?? script.cta,
        tags: res.script.tags?.length ? res.script.tags : script.tags,
        scenes: reindex(mergedScenes),
      };
      const nextSpeakers = getSpeakers(translated);
      const nextMap = buildVoiceMap(nextSpeakers, translated.cast, voices, false);
      updateForm({ script: translated, voice: nextMap[nextSpeakers[0] ?? ""] || form.voice, voiceMap: nextMap });
      if (activeStoryboard) await persistStoryboard(false, translated);
      toast.ok(`Translated dialogue to ${langLabel} — existing scene videos preserved`);
    } catch {}
  };

  const hasNamedSpeaker = speakers.some((sp) => sp.trim().toLowerCase() !== "narrator");
  const isDialogueMode = form.speechMode === "dialogue" || speakers.length > 1 || hasNamedSpeaker;

  const buildCandidateRequest = (
    stage: "voice" | "visuals" | "all",
    opts?: { reuseVoiceover?: boolean; reuseVisuals?: boolean; forceReuseVisuals?: boolean; regenerateScenes?: number[] },
  ): RenderRequest => ({
    ...form,
    source: "custom",
    script,
    projectName,
    featuring: chosenModels,
    voiceMap: buildVoiceMap(speakers),
    speechMode: isDialogueMode ? "dialogue" : "narrator",
    stage,
    reuseVoiceover: opts?.reuseVoiceover ?? false,
    reuseVisuals: opts?.reuseVisuals ?? false,
    forceReuseVisuals: opts?.forceReuseVisuals ?? false,
    regenerateScenes: opts?.regenerateScenes ?? [],
  });

  const planEnabled = hasScript && (step === "videos" || step === "export");
  const planCandidate = planEnabled
    ? (() => {
        const parsed = renderRequest.safeParse(
          buildCandidateRequest(step === "videos" ? "visuals" : "all", {
            reuseVoiceover: hasVoice,
            reuseVisuals: readyVisualCount > 0,
            forceReuseVisuals,
          }),
        );
        return parsed.success ? parsed.data : null;
      })()
    : null;
  const planQuery = useRenderPlan(planCandidate, planEnabled);
  const plan = planQuery.data ?? null;
  const planChecking = planEnabled && planQuery.isFetching && !plan;
  const planPaidRegenerate = plan?.summary.paidRegenerate ?? 0;
  const planExistingReplaced = plan?.summary.existingClipsReplaced ?? 0;
  const planAllVisualsReused = plan !== null && plan.summary.regenerate === 0;
  const planVoiceReused = plan !== null && plan.voice.action === "reuse";
  const planLocalAdjust = plan ? plan.summary.retime + plan.summary.reanimate : 0;
  const isManualMode = form.videoEngine === "manual";
  const manualMissingCount = isManualMode
    ? script.scenes.filter((sc, idx) => {
        const hasExisting = assets?.scenes.some((a) => a.index === idx + 1 && (a.clipUrl || a.imageUrl));
        return !sc.media_path && !hasExisting;
      }).length
    : 0;

  const runStage = (
    stage: "voice" | "visuals" | "all",
    opts?: { reuseVoiceover?: boolean; reuseVisuals?: boolean; forceReuseVisuals?: boolean; regenerateScenes?: number[] },
  ) => {
    const candidate = buildCandidateRequest(stage, opts);
    const check = renderRequest.safeParse(candidate);
    if (!check.success) {
      toast.bad(check.error.issues[0]?.message || "Add spoken text to every scene first.");
      return;
    }
    start.mutate(check.data);
  };

  /** Guard paid AI regenerations that replace existing clips on disk behind an explicit confirmation dialog. */
  const requestRun = (
    stage: "visuals" | "all",
    opts: { reuseVoiceover?: boolean; reuseVisuals?: boolean; forceReuseVisuals?: boolean; regenerateScenes?: number[] },
  ) => {
    const isRegenAll = opts.reuseVisuals === false && readyVisualCount > 0;
    const usesPaidEngine = form.videoEngine === "gemini" || form.videoEngine === "heygen" || form.imageEngine === "gemini";

    if (isRegenAll && usesPaidEngine) {
      setPendingConfirm({
        stage,
        opts,
        title: `Regenerate all ${script.scenes.length} scenes with paid AI?`,
        description: `This will discard ${readyVisualCount} existing clip${readyVisualCount === 1 ? "" : "s"} on disk and call paid AI (${form.videoEngine !== "none" ? form.videoEngine : form.imageEngine}) to generate all ${script.scenes.length} scenes from scratch.`,
      });
      return;
    }

    if (!opts.forceReuseVisuals && plan && planPaidRegenerate > 0 && planExistingReplaced > 0) {
      const affected = plan.scenes
        .filter((sc) => sc.action === "regenerate" && sc.paid)
        .map((sc) => `Scene ${sc.index}: ${sc.reason}`)
        .join(" • ");
      setPendingConfirm({
        stage,
        opts,
        title: `Regenerate ${planPaidRegenerate} scene${planPaidRegenerate === 1 ? "" : "s"} with paid AI?`,
        description: `${planExistingReplaced} existing clip${planExistingReplaced === 1 ? "" : "s"} on disk will be replaced by Gemini (${affected}). To keep your existing clips at $0, click Cancel and turn on "Keep existing clips ($0, re-time locally)" above.`,
      });
      return;
    }

    runStage(stage, opts);
  };

  const selectedSubStyle = options.subtitleStyles.find((st) => st.value === form.subtitleStyle);
  const fullModels = chosenModels.length >= options.myModels.maxFeatured;
  const flowVideoEngines = filterFlowEngines(options.videoEngines, flow.allowedVideoEngines);
  const flowImageEngines = filterFlowEngines(options.imageEngines, flow.allowedImageEngines);
  const flowTtsEngines = filterFlowEngines(options.ttsEngines, flow.allowedTtsEngines);

  return (
    <VStack gap={4}>
      {/* Compact Project Bar + 5-Step Creative Workflow */}
      <Card padding={3}>
        <VStack gap={3}>
          <HStack justify="between" align="end" wrap="wrap" gap={3}>
            <div style={{ minWidth: 260, flex: "1 1 280px" }}>
              <Selector
                label="Project"
                options={savedStoryboards.filter((sb) => sb.flow === flow.id).map((sb) => ({
                  value: sb.id,
                  label: sb.variantLabel ? `${sb.name} — ${sb.variantLabel}` : sb.name,
                  description: `${sb.script.scenes.length} scenes`,
                }))}
                value={activeStoryboard?.id ?? null}
                hasClear
                placeholder={script.title}
                onChange={(id) => {
                  if (!id) {
                    setActiveStoryboard(null);
                    setVariantLabel("");
                    navigate(studioPath(step, null));
                    return;
                  }
                  const picked = savedStoryboards.find((sb) => sb.id === id);
                  if (picked) {
                    onClearProject?.();
                    openStoryboard(picked);
                    setStep("storyboard", picked.id);
                  }
                }}
              />
            </div>

            <HStack gap={2} wrap="wrap" align="center">
              <Button
                label="New Story"
                size="sm"
                variant="primary"
                icon={<Plus size={14} />}
                onClick={() => {
                  startNewProject(flow.id);
                  setStep("story", null);
                  toast.ok("Started a new story from scratch");
                }}
              />
              <Button label="Save" size="sm" variant="secondary" icon={<Save size={14} />} isDisabled={!hasScript} isLoading={createSb.isPending || updateSb.isPending} onClick={() => persistStoryboard(false)} />
              <Button label="Copy" size="sm" variant="secondary" icon={<CopyPlus size={14} />} isDisabled={!hasScript} isLoading={createSb.isPending} onClick={() => setVariantModal("create")} />
              {activeStoryboard && (
                <Button label="Rename" size="sm" variant="secondary" icon={<Pencil size={14} />} isLoading={updateSb.isPending} onClick={() => setVariantModal("rename")} />
              )}
              {(activeStoryboard || hasScript) && (
                <Button
                  label={activeStoryboard ? "Delete project" : "Clear draft"}
                  size="sm"
                  variant="secondary"
                  icon={<Trash2 size={14} />}
                  isLoading={deleteSb.isPending}
                  onClick={() => setConfirmDeleteSb(true)}
                />
              )}
            </HStack>
          </HStack>

          <HStack gap={2} align="center" wrap="wrap">
            <Badge label={flow.label} variant="info" />
            <Text size="sm" color="secondary">
              {flow.description}
            </Text>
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

      {/* Sticky Top Visual Timeline Strip — stays visible while scrolling across every step */}
      <div {...stylex.props(s.stickyTimeline)}>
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
          onRegenerateScene={(idx) =>
            runStage("visuals", {
              reuseVoiceover: hasVoice,
              reuseVisuals: true,
              regenerateScenes: [idx + 1],
            })
          }
          busy={busy || start.isPending}
        />
      </div>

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
              <HStack gap={2} align="center">
                <span {...stylex.props(s.stepDot, s.dotVermilion)}>
                  <Sparkles size={15} />
                </span>
                <VStack gap={0}>
                  <Text weight="medium">Describe the reel you want to create</Text>
                  <Text size="sm" color="secondary">
                    Write a 4–5 line story or idea. The AI will break it into connected scenes, identify the speaking characters, and create a shared visual style.
                  </Text>
                </VStack>
              </HStack>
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
                value={form.speechMode || "dialogue"}
                onChange={(mode) => {
                  const speechMode = mode === "narrator" ? "narrator" : "dialogue";
                  updateForm({ speechMode });
                  if (activeStoryboard) updateSb.mutate({ id: activeStoryboard.id, payload: { speechMode } });
                }}
              >
                <SegmentedControlItem value="dialogue" label="Characters speak (optional narrator)" />
                <SegmentedControlItem value="narrator" label="Narrator only" />
              </SegmentedControl>
              <HStack gap={2} align="end" wrap="wrap">
                <div style={{ flex: 1, minWidth: 240 }}>
                  {knownModels.length > 0 ? (
                    <MultiSelector
                      label="Cast / Character models (for consistent & multipart reels)"
                      isOptional
                      options={knownModels.map((m) => ({
                        value: m.id,
                        label: m.name,
                        disabled: fullModels && !chosenModels.includes(m.id),
                      }))}
                      value={chosenModels}
                      onChange={(featuring) => updateForm({ featuring })}
                      placeholder="Optional — pick reusable AI or photo models"
                      triggerDisplay="badges"
                      hasClear
                    />
                  ) : (
                    <Text size="sm" color="secondary">
                      Want the same character across multipart reels? Create an AI model in Models Studio first.
                    </Text>
                  )}
                </div>
                <Button label={knownModels.length > 0 ? "Edit Models" : "Create AI Model"} icon={<UserPlus size={14} />} size="sm" variant="secondary" onClick={onModels} />
              </HStack>
              <Grid columns={2} gap={3}>
                <Selector
                  label="Language"
                  options={options.languages}
                  value={form.language}
                  onChange={(value) => {
                    const next = options.languages.find((l) => l.value === value);
                    if (next) updateForm({ language: next.value, voice: form.ttsEngine === "gemini" || next.voices.includes(form.voice) ? form.voice : next.defaultVoice });
                  }}
                />
                <Selector label="Scenes" options={SCENE_COUNTS} value={sceneCount} onChange={(v) => v && setSceneCount(v)} />
              </Grid>
              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                <Text size="sm" color="secondary">
                  Script writing runs locally via <strong>agy CLI</strong> — even a 1-line idea generates a complete script.
                </Text>
                <HStack gap={2} align="center">
                  <ModelLogsButton label="View agy Logs" />
                  <Button
                    label={script.scenes.length > 0 && script.scenes[0]?.text ? "Regenerate Script" : "Generate Script"}
                    variant={script.scenes.length > 0 && script.scenes[0]?.text ? "secondary" : "primary"}
                    icon={<Wand2 size={15} />}
                    isDisabled={storyBrief.trim().length < 3}
                    isLoading={draft.isPending || createSb.isPending}
                    onClick={handleGenerateStoryboard}
                  />
                </HStack>
              </HStack>

              {/* Generated Script Preview — review, regenerate, then move to Storyboard */}
              {script.scenes.length > 0 && script.scenes.some((sc) => sc.text.trim()) && (
                <Card padding={3}>
                  <VStack gap={3}>
                    <HStack justify="between" align="center" wrap="wrap" gap={2}>
                      <VStack gap={0}>
                        <HStack gap={2} align="center">
                          <Text weight="medium">Generated Script: {script.title || "Untitled Short"}</Text>
                          <Badge label={`${script.scenes.length} scenes`} variant="success" />
                        </HStack>
                        {script.hook && (
                          <Text size="sm" color="secondary">
                            Hook: {script.hook}
                          </Text>
                        )}
                      </VStack>
                      <HStack gap={2}>
                        <Button
                          label="Regenerate Script"
                          size="sm"
                          variant="secondary"
                          icon={<Wand2 size={13} />}
                          isDisabled={storyBrief.trim().length < 3 || draft.isPending}
                          isLoading={draft.isPending}
                          onClick={handleGenerateStoryboard}
                        />
                        <Button
                          label="Create Storyboard →"
                          size="sm"
                          variant="primary"
                          onClick={() => setStep("storyboard", activeStoryboard?.id ?? null)}
                        />
                      </HStack>
                    </HStack>
                    <VStack gap={2}>
                      {script.scenes.map((sc, i) => (
                        <div
                          key={sc.index ?? i}
                          style={{
                            padding: "8px 10px",
                            borderRadius: 8,
                            border: "1px solid var(--color-border)",
                            backgroundColor: "var(--color-background-surface)",
                          }}
                        >
                          <HStack gap={2} align="center" wrap="wrap">
                            <Badge label={`Scene ${i + 1}`} variant="neutral" />
                            {sc.speaker && <Badge label={sc.speaker} variant="info" />}
                          </HStack>
                          <Text size="sm" style={{ marginTop: 4 }}>
                            {sc.text}
                          </Text>
                        </div>
                      ))}
                    </VStack>
                  </VStack>
                </Card>
              )}
              {hasScript && flow.controls.showStickAssetsPanel && (
                <StoryAssetsPanel
                  script={script}
                  featuring={form.featuring}
                  onAutoFeature={(ids) => updateForm({ featuring: ids })}
                  onApplyEnrichedSticks={(sticks) =>
                    updateScript((prev) => ({
                      ...prev,
                      scenes: prev.scenes.map((sc, i) => ({
                        ...sc,
                        stick: (sticks[i] as SceneDraft["stick"]) ?? sc.stick,
                      })),
                    }))
                  }
                />
              )}
            </VStack>
          )}

          {/* STEP 2: STORYBOARD & FEEDBACK LOOP */}
          {step === "storyboard" && (
            <VStack gap={4}>
              <StoryAssetsPanel
                script={script}
                featuring={form.featuring}
                onAutoFeature={(ids) => updateForm({ featuring: ids })}
              />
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
                    <ModelLogsButton label="Logs" />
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
                  flowControls={flow.controls}
                  knownModels={knownModels}
                  reelFeaturing={chosenModels}
                  onChange={(patch) => updateScene(safeIdx, patch)}
                  onRegenerateNow={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: true, regenerateScenes: [safeIdx + 1] })}
                />
              )}

              {hasScript && flow.controls.showStickAssetsPanel && (
                <StoryAssetsPanel
                  script={script}
                  featuring={form.featuring}
                  onAutoFeature={(ids) => updateForm({ featuring: ids })}
                  onApplyEnrichedSticks={(sticks) =>
                    updateScript((prev) => ({
                      ...prev,
                      scenes: prev.scenes.map((sc, i) => ({
                        ...sc,
                        stick: (sticks[i] as SceneDraft["stick"]) ?? sc.stick,
                      })),
                    }))
                  }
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
                <HStack gap={2} align="center">
                  <span {...stylex.props(s.stepDot, s.dotSky)}>
                    <Mic size={15} />
                  </span>
                  <VStack gap={0}>
                    <Text weight="medium">Voices for your scenes</Text>
                    <Text size="sm" color="secondary">
                      Voices are auto-cast by character gender, age, and role. Preview or adjust any voice before generating.
                    </Text>
                  </VStack>
                </HStack>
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

              {flow.controls.showUseVideoAudioToggle && (
                <Switch
                  label="Use video model's built-in audio (skip separate TTS — for Gemini Veo / HeyGen)"
                  value={Boolean(form.useVideoAudio)}
                  onChange={(useVideoAudio) => updateForm({ useVideoAudio })}
                  labelPosition="start"
                  labelSpacing="spread"
                  width="100%"
                />
              )}

              {flow.controls.showUseVideoAudioToggle && form.useVideoAudio ? (
                <Card padding={3}>
                  <VStack gap={1}>
                    <HStack justify="between" align="center">
                      <Text size="sm" weight="medium">
                        Using native audio from your scene video clips
                      </Text>
                      <Badge label="TTS skipped" variant="success" />
                    </HStack>
                    <Text size="sm" color="secondary">
                      Each scene&apos;s spoken dialogue will be included in the video prompt, and the audio inside your generated/uploaded clips will be preserved and synced automatically.
                    </Text>
                  </VStack>
                </Card>
              ) : (
                <>
                  <Grid columns={2} gap={3}>
                    <Selector
                      label="Voice provider"
                      options={engineChoices(flowTtsEngines)}
                      value={pickAllowedEngine(form.ttsEngine, options.ttsEngines, flow.allowedTtsEngines, flow.defaults.ttsEngine)}
                      onChange={(value) => {
                        if (!value) return;
                        const nextVoices = voicesForProvider(value, form.language);
                        const nextDefault =
                          value === "gemini"
                            ? options.gemini.defaultVoice
                            : value === "macos"
                              ? (nextVoices[0]?.value ?? options.macos?.defaultVoice ?? "Samantha")
                              : (language?.defaultVoice ?? options.defaults.voice);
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
                        const nextVoices = voicesForProvider(form.ttsEngine, next.value);
                        const nextDefault =
                          form.ttsEngine === "gemini"
                            ? form.voice
                            : form.ttsEngine === "macos"
                              ? (nextVoices[0]?.value ?? options.macos?.defaultVoice ?? "Samantha")
                              : next.defaultVoice;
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
                </>
              )}

              <HStack justify="between" wrap="wrap" gap={2}>
                {!form.useVideoAudio ? (
                  <Button
                    label={hasVoice ? "Regenerate Voices" : "Generate Voices"}
                    variant={hasVoice ? "secondary" : "primary"}
                    icon={hasVoice ? <Check size={15} /> : <Mic size={15} />}
                    isDisabled={!hasScript || busy || start.isPending}
                    onClick={() => runStage("voice")}
                  />
                ) : (
                  <span />
                )}
                <Button label="Next: Scene Videos →" variant={hasVoice || form.useVideoAudio ? "primary" : "secondary"} isDisabled={!hasScript} onClick={() => setStep("videos")} />
              </HStack>
            </VStack>
          )}

          {/* STEP 4: CONNECTED SCENE VIDEOS */}
          {step === "videos" && (
            <VStack gap={4}>
              <HStack gap={2} align="center">
                <span {...stylex.props(s.stepDot, s.dotEmerald)}>
                  <ImageIcon size={15} />
                </span>
                <VStack gap={0}>
                  <Text weight="medium">Connected scene visuals &amp; videos</Text>
                  <Text size="sm" color="secondary">
                    The shared visual style below is carried into every scene so all clips look connected and flow into one cohesive reel.
                  </Text>
                </VStack>
              </HStack>

              {flow.controls.showVisualStyleGuide && (
                <TextArea
                  label="Visual style guide"
                  value={script.visual_style || ""}
                  onChange={(visual_style) => updateScript((prev) => ({ ...prev, visual_style }))}
                  placeholder="e.g. Cozy late-night bedroom lit by warm lamp and blue phone screen, consistent animated style, Kid in red hoodie, Mom in glasses"
                  rows={2}
                />
              )}

              {(flow.controls.showVideoEngineSelector || flow.controls.showImageEngineSelector) && (
                <Grid columns={flow.controls.showVideoEngineSelector && flow.controls.showImageEngineSelector ? 2 : 1} gap={3}>
                  {flow.controls.showVideoEngineSelector && (
                    <Selector
                      label="AI video engine"
                      options={engineChoices(flowVideoEngines)}
                      value={pickAllowedEngine(form.videoEngine, options.videoEngines, flow.allowedVideoEngines, flow.defaults.videoEngine)}
                      onChange={(v) => v && updateForm({ videoEngine: v })}
                    />
                  )}
                  {flow.controls.showImageEngineSelector && (
                    <Selector
                      label="Image generator"
                      options={engineChoices(flowImageEngines)}
                      value={pickAllowedEngine(form.imageEngine, options.imageEngines, flow.allowedImageEngines, flow.defaults.imageEngine)}
                      onChange={(v) => v && updateForm({ imageEngine: v })}
                    />
                  )}
                </Grid>
              )}

              {flow.controls.showRemotionNote && (
                <HStack gap={2} align="center" wrap="wrap">
                  <Badge label="Remotion Ready" variant="info" />
                  <Text size="sm" color="secondary">
                    Generates vertical scene images with Ken Burns motion and exports remotion_composition.json for Remotion composability.
                  </Text>
                </HStack>
              )}

              {flow.controls.showUseVideoAudioToggle && (
                <Switch
                  label="Use video model's built-in audio (skip separate TTS & include spoken dialogue in video prompts)"
                  value={Boolean(form.useVideoAudio)}
                  onChange={(useVideoAudio) => updateForm({ useVideoAudio })}
                  labelPosition="start"
                  labelSpacing="spread"
                  width="100%"
                />
              )}

              {flow.controls.showManualClipTools && isManualMode && (
                <ManualGeminiStudio
                  script={script}
                  storyboardId={activeStoryboard?.id ?? null}
                  selectedIdx={safeIdx}
                  assets={assets}
                  knownModels={knownModels}
                  reelFeaturing={chosenModels}
                  isDialogue={isDialogueMode}
                  useVideoAudio={Boolean(form.useVideoAudio)}
                  onEnsureSaved={async () => {
                    if (activeStoryboard?.id) return activeStoryboard.id;
                    const saved = await persistStoryboard(false);
                    return saved?.id ?? null;
                  }}
                  onSelectScene={setSelectedIdx}
                  onUpdateScene={updateScene}
                />
              )}

              {flow.controls.showModelsCast && (
                knownModels.length > 0 ? (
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
                )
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
                  flowControls={flow.controls}
                  knownModels={knownModels}
                  reelFeaturing={chosenModels}
                  onChange={(patch) => updateScene(safeIdx, patch)}
                  onRegenerateNow={() => runStage("visuals", { reuseVoiceover: hasVoice, reuseVisuals: true, regenerateScenes: [safeIdx + 1] })}
                />
              )}

              <RenderPlanPanel
                plan={plan}
                isPending={planQuery.isPending}
                error={planQuery.error}
                enabled={hasScript && step === "videos"}
                forceReuseVisuals={forceReuseVisuals}
                onToggleForceReuse={setForceReuseVisuals}
                onSelectScene={setSelectedIdx}
                onRegenerateScene={(sceneNum) =>
                  runStage("visuals", {
                    reuseVoiceover: hasVoice,
                    reuseVisuals: true,
                    regenerateScenes: [sceneNum],
                  })
                }
                busy={busy || start.isPending}
              />

              <HStack justify="between" wrap="wrap" gap={2}>
                <HStack gap={2} wrap="wrap">
                  <Button
                    label={
                      manualMissingCount > 0
                        ? `Attach ${manualMissingCount} Missing Clip${manualMissingCount === 1 ? "" : "s"} First`
                        : planChecking
                          ? "Checking reuse…"
                          : plan
                            ? planAllVisualsReused && planLocalAdjust === 0
                              ? `All ${script.scenes.length} Scenes Up to Date`
                              : planAllVisualsReused
                                ? isManualMode
                                  ? `Fit ${planLocalAdjust} Uploaded Clip${planLocalAdjust === 1 ? "" : "s"} Locally ($0)`
                                  : `Re-time ${planLocalAdjust} Scene${planLocalAdjust === 1 ? "" : "s"} Locally ($0)`
                                : planPaidRegenerate > 0
                                  ? `Generate ${plan.summary.regenerate} Scene${plan.summary.regenerate === 1 ? "" : "s"} (${planPaidRegenerate} Paid AI)`
                                  : `Generate ${plan.summary.regenerate} Scene${plan.summary.regenerate === 1 ? "" : "s"}`
                            : readyVisualCount > 0
                              ? `Update Changed / Missing (${readyVisualCount}/${script.scenes.length} on disk)`
                              : `Generate All Scene Videos (0/${script.scenes.length})`
                    }
                    variant={planAllVisualsReused && planLocalAdjust === 0 ? "secondary" : "primary"}
                    icon={planAllVisualsReused && planLocalAdjust === 0 ? <Check size={15} /> : <ImageIcon size={15} />}
                    isDisabled={!hasScript || busy || start.isPending || planChecking || manualMissingCount > 0}
                    onClick={() =>
                      requestRun("visuals", {
                        reuseVoiceover: hasVoice,
                        reuseVisuals: readyVisualCount > 0,
                        forceReuseVisuals,
                      })
                    }
                  />
                  {readyVisualCount > 0 && !isManualMode && (
                    <Button
                      label="Regenerate All"
                      variant="ghost"
                      size="sm"
                      isDisabled={!hasScript || busy || start.isPending}
                      onClick={() => requestRun("visuals", { reuseVoiceover: hasVoice, reuseVisuals: false })}
                    />
                  )}
                </HStack>
                <Button label="Next: Subtitles & Export →" variant={planAllVisualsReused ? "primary" : "secondary"} isDisabled={!hasScript} onClick={() => setStep("export")} />
              </HStack>
            </VStack>
          )}

          {/* STEP 5: OPTIONAL SUBTITLES & FINAL EXPORT */}
          {step === "export" && (
            <VStack gap={4}>
              <HStack gap={2} align="center">
                <span {...stylex.props(s.stepDot, s.dotAmber)}>
                  <Film size={15} />
                </span>
                <VStack gap={0}>
                  <Text weight="medium">Subtitles &amp; Final Reel Export</Text>
                  <Text size="sm" color="secondary">
                    Choose whether to burn subtitles into the reel, then assemble the final video from your reviewed voices and scene clips.
                  </Text>
                </VStack>
              </HStack>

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

              <RenderPlanPanel
                plan={plan}
                isPending={planQuery.isPending}
                error={planQuery.error}
                enabled={hasScript && step === "export"}
                forceReuseVisuals={forceReuseVisuals}
                onToggleForceReuse={setForceReuseVisuals}
                onSelectScene={(idx) => {
                  setSelectedIdx(idx);
                  setStep("videos");
                }}
              />

              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                <HStack gap={2} wrap="wrap">
                  <Badge
                    label={
                      form.useVideoAudio
                        ? "Using video clip audio"
                        : plan
                          ? planVoiceReused
                            ? "Voice reused"
                            : "Voice will regenerate"
                          : hasVoice
                            ? "Voice on disk"
                            : "Voice will generate"
                    }
                    variant={form.useVideoAudio ? "success" : plan ? (planVoiceReused ? "success" : "warning") : "neutral"}
                  />
                  <Badge
                    label={
                      planChecking
                        ? "Checking scenes…"
                        : plan
                          ? planAllVisualsReused
                            ? planLocalAdjust > 0
                              ? "All scenes reused (local re-time, $0)"
                              : "All scenes reused ($0)"
                            : planPaidRegenerate > 0
                              ? `${plan.summary.regenerate} scene${plan.summary.regenerate === 1 ? "" : "s"} will regenerate (${planPaidRegenerate} paid AI)`
                              : `${plan.summary.regenerate} scene${plan.summary.regenerate === 1 ? "" : "s"} will regenerate`
                          : `${readyVisualCount}/${script.scenes.length} clips on disk`
                    }
                    variant={
                      plan
                        ? planAllVisualsReused
                          ? "success"
                          : planPaidRegenerate > 0
                            ? "error"
                            : "warning"
                        : "neutral"
                    }
                  />
                </HStack>
                <HStack gap={2}>
                  <Button
                    label={
                      manualMissingCount > 0
                        ? `Attach ${manualMissingCount} Missing Clip${manualMissingCount === 1 ? "" : "s"} in Step 4`
                        : planChecking
                          ? "Checking reuse…"
                          : plan
                            ? planAllVisualsReused && planVoiceReused
                              ? "Export Final Reel (~5s, $0)"
                              : planAllVisualsReused
                                ? "Generate Voice & Export ($0 visuals)"
                                : planPaidRegenerate > 0
                                  ? `Generate ${planPaidRegenerate} Paid AI Scene${planPaidRegenerate === 1 ? "" : "s"} & Export`
                                  : `Generate ${plan.summary.regenerate} Scene${plan.summary.regenerate === 1 ? "" : "s"} & Export`
                            : "Export Reel"
                    }
                    variant="primary"
                    icon={planAllVisualsReused ? <Film size={16} /> : <Sparkles size={16} />}
                    isDisabled={!hasScript || busy || start.isPending || planChecking || manualMissingCount > 0}
                    isLoading={start.isPending}
                    onClick={() =>
                      requestRun("all", {
                        reuseVoiceover: hasVoice,
                        reuseVisuals: readyVisualCount > 0,
                        forceReuseVisuals,
                      })
                    }
                  />
                </HStack>
              </HStack>
            </VStack>
          )}
        </Card>
      </div>

      <AlertDialog
        isOpen={pendingConfirm !== null}
        onOpenChange={(open) => {
          if (!open) setPendingConfirm(null);
        }}
        title={pendingConfirm?.title ?? "Regenerate scenes with paid AI?"}
        description={pendingConfirm?.description ?? ""}
        cancelLabel="Cancel"
        actionLabel="Regenerate with AI"
        isActionLoading={start.isPending}
        onAction={() => {
          if (!pendingConfirm) return;
          const { stage, opts } = pendingConfirm;
          setPendingConfirm(null);
          runStage(stage, opts);
        }}
      />

      <AlertDialog
        isOpen={confirmDeleteSb}
        onOpenChange={setConfirmDeleteSb}
        title={activeStoryboard ? `Delete "${activeStoryboard.name}"?` : "Clear current draft?"}
        description={
          activeStoryboard
            ? "This permanently deletes the saved project and its intermediate project files (voices and scene clips). Any already-exported MP4 videos in your Library stay intact."
            : "This resets the current unsaved scenes and story brief back to a blank draft."
        }
        cancelLabel="Cancel"
        actionLabel={activeStoryboard ? "Delete project" : "Clear draft"}
        isActionLoading={deleteSb.isPending}
        onAction={async () => {
          if (activeStoryboard) {
            await deleteSb.mutateAsync(activeStoryboard.id);
          }
          setConfirmDeleteSb(false);
          startNewProject(flow.id);
          setStep("story", null);
        }}
      />

      {variantModal === "create" && (
        <VariantDialog
          mode="create"
          initialName={script.title}
          initialVariantLabel={variantLabel}
          initialFlow={flow.id}
          hasVisuals={readyVisualCount > 0}
          hasAudio={hasVoice}
          busy={createSb.isPending}
          onClose={() => setVariantModal(null)}
          onSubmit={handleCreateVariant}
        />
      )}

      {variantModal === "rename" && activeStoryboard && (
        <VariantDialog
          mode="rename"
          initialName={activeStoryboard.name}
          initialVariantLabel={variantLabel}
          busy={updateSb.isPending}
          onClose={() => setVariantModal(null)}
          onSubmit={handleRenameVariant}
        />
      )}
    </VStack>
  );
}

export function TimelineStudio({ options, ...rest }: Omit<Props, "options"> & { options: Options | undefined }) {
  return options ? <Studio options={options} {...rest} /> : <Skeleton height={620} />;
}
