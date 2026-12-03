import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { FileInput } from "@astryxdesign/core/FileInput";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import * as stylex from "@stylexjs/stylex";
import { AlertTriangle, Check, Copy, Download, ExternalLink, Film, FolderSync, Plug, Sparkles, Square, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import type { DraftScript, SceneDraft } from "../../shared/schema";
import { type MyModel, type ProjectAssets, api } from "../api";
import { useStartWatcher, useStopWatcher, useUploadFile, useWatcherStatus } from "../queries";
import { toast } from "../toast";

const VEO_CAP_SEC = 8.5;

const s = stylex.create({
  shell: {
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--studio-emerald)",
    backgroundColor: "var(--color-background-surface)",
    overflow: "hidden",
  },
  header: {
    paddingBlock: "var(--spacing-3)",
    paddingInline: "var(--spacing-3)",
    borderBottomWidth: 1,
    borderBottomStyle: "solid",
    borderBottomColor: "var(--color-border)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  tipBox: {
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-2)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-card)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    display: "flex",
    alignItems: "flex-start",
    gap: "var(--spacing-2)",
  },
  watcherBar: {
    paddingBlock: "var(--spacing-3)",
    paddingInline: "var(--spacing-3)",
    borderBottomWidth: 1,
    borderBottomStyle: "solid",
    borderBottomColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  modelsBar: {
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    borderBottomWidth: 1,
    borderBottomStyle: "solid",
    borderBottomColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card)",
    display: "flex",
    alignItems: "center",
    gap: "var(--spacing-3)",
    flexWrap: "wrap",
  },
  modelChip: {
    display: "inline-flex",
    alignItems: "center",
    gap: "var(--spacing-2)",
    paddingBlock: "4px",
    paddingInline: "8px",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-surface)",
    textDecoration: "none",
    color: "inherit",
  },
  avatar: {
    width: 28,
    height: 28,
    borderRadius: 6,
    objectFit: "cover",
    display: "block",
  },
  list: {
    padding: "var(--spacing-3)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  sceneCard: {
    padding: "var(--spacing-3)",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  sceneCardActive: {
    borderColor: "var(--studio-sky)",
  },
  promptBox: {
    margin: 0,
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-2)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-surface)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    fontSize: 12,
    lineHeight: 1.45,
    whiteSpace: "pre-wrap",
    wordBreak: "break-word",
    fontFamily: "var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace)",
    color: "var(--color-text-primary)",
  },
  extLink: {
    display: "inline-flex",
    alignItems: "center",
    gap: 5,
    paddingBlock: "5px",
    paddingInline: "10px",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card)",
    color: "var(--color-text-primary)",
    fontSize: 12,
    fontWeight: 500,
    textDecoration: "none",
  },
});

/** Build a standalone single-shot Veo prompt for one scene so Gemini Web/Flow generates 1 clip per scene. */
export function buildVeoPrompt({
  script,
  scene,
  sceneIndex,
  models,
  isDialogue,
  useVideoAudio = false,
  targetDurationSec,
}: {
  script: DraftScript;
  scene: SceneDraft;
  sceneIndex: number;
  models: MyModel[];
  isDialogue: boolean;
  useVideoAudio?: boolean;
  targetDurationSec: number | null;
}): string {
  const sec = targetDurationSec ? Math.min(8, Math.max(3, Math.round(targetDurationSec))) : 6;
  const parts: string[] = [
    `Generate ONE standalone vertical 9:16 video clip (~${sec}s) for ONLY this single shot (Scene ${sceneIndex + 1} of ${script.scenes.length}). Single continuous shot, no text overlays, no watermarks, no montage of other scenes.`,
  ];
  if (script.visual_style?.trim()) {
    parts.push(`Visual style: ${script.visual_style.trim()}.`);
  }
  if (models.length > 0) {
    const castDesc = models
      .map((m) => `${m.name} (${m.kind}${m.style ? `, ${m.style}` : ""}: ${m.description})`)
      .join("; ");
    parts.push(`Maintain exact character consistency and likeness from the attached reference portrait(s) across every shot: ${castDesc}.`);
  }
  const shot = (scene.visual_prompt || scene.text || "").trim();
  if (shot) parts.push(`Shot: ${shot}.`);
  const speaker = (scene.speaker || "").trim();
  const isCharacterSpeaking = isDialogue || (Boolean(speaker) && speaker.toLowerCase() !== "narrator");
  if (useVideoAudio && scene.text?.trim()) {
    if (isCharacterSpeaking) {
      const who = speaker || "the character";
      parts.push(
        `ON-CAMERA CHARACTER DIALOGUE (NO off-screen narrator): ${who} speaks directly on camera with expressive face and natural lip-sync, saying: "${scene.text.trim()}". Only ${who} speaks on screen with matching ambient sound.`,
      );
    } else {
      parts.push(`Voiceover narration: "${scene.text.trim()}". Include natural ambient sound.`);
    }
  } else if (isCharacterSpeaking) {
    const who = speaker || "the character";
    parts.push(`Action: ${who} is visibly speaking on camera with expressive facial animation and natural lip movement (NO off-screen narrator; ambient audio only, no background music).`);
  }
  if (sceneIndex > 0) {
    const prev = script.scenes[sceneIndex - 1];
    const prevHint = (prev?.visual_prompt || prev?.text || "").slice(0, 90).trim();
    if (prevHint) parts.push(`Visual continuity from previous shot: ${prevHint}.`);
  }
  return parts.join(" ");
}

type Props = {
  script: DraftScript;
  storyboardId: string | null;
  selectedIdx: number;
  assets: ProjectAssets | undefined;
  knownModels: MyModel[];
  reelFeaturing: string[];
  isDialogue: boolean;
  useVideoAudio?: boolean;
  onEnsureSaved: () => Promise<string | null>;
  onSelectScene: (idx: number) => void;
  onUpdateScene: (idx: number, patch: Partial<SceneDraft>) => void;
};

/** Guided 1-clip-per-scene workflow for generating scene clips with a Gemini Web / Flow subscription ($0 API cost). */
export function ManualGeminiStudio({
  script,
  storyboardId,
  selectedIdx,
  assets,
  knownModels,
  reelFeaturing,
  isDialogue,
  useVideoAudio = false,
  onEnsureSaved,
  onSelectScene,
  onUpdateScene,
}: Props) {
  const upload = useUploadFile();
  const watcherQuery = useWatcherStatus(true);
  const startWatcher = useStartWatcher();
  const stopWatcher = useStopWatcher();
  const watcher = watcherQuery.data ?? null;
  const bulkInputRef = useRef<HTMLInputElement | null>(null);
  const [folderInput, setFolderInput] = useState<string | null>(null);
  const [showApiInfo, setShowApiInfo] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [uploadingIdx, setUploadingIdx] = useState<number | null>(null);
  const [bulkUploading, setBulkUploading] = useState(false);

  const effectiveFolder = folderInput ?? watcher?.folder ?? watcher?.defaultFolder ?? "~/Downloads/faceless-clips";
  const isWatchingThis = Boolean(watcher?.active && storyboardId && watcher.storyboardId === storyboardId);

  const toggleWatcher = async () => {
    if (isWatchingThis) {
      await stopWatcher.mutateAsync();
      return;
    }
    const sbId = storyboardId || (await onEnsureSaved());
    if (!sbId) return;
    await startWatcher.mutateAsync({ storyboardId: sbId, folder: effectiveFolder });
  };

  const modelsForScene = (sc: SceneDraft): MyModel[] => {
    const ids = sc.featuring && sc.featuring.length > 0 ? sc.featuring : reelFeaturing;
    return ids.map((id) => knownModels.find((m) => m.id === id)).filter((m): m is MyModel => Boolean(m));
  };

  const allUsedModels = Array.from(
    new Map(
      script.scenes
        .flatMap((sc) => modelsForScene(sc))
        .map((m) => [m.id, m] as const),
    ).values(),
  );

  const prompts = script.scenes.map((sc, idx) =>
    buildVeoPrompt({
      script,
      scene: sc,
      sceneIndex: idx,
      models: modelsForScene(sc),
      isDialogue,
      useVideoAudio,
      targetDurationSec: assets?.voice?.sceneDurations?.[idx] ?? sc.duration_estimate ?? null,
    }),
  );

  const sceneHasClip = (sc: SceneDraft, idx: number) => {
    const hasExisting = assets?.scenes.some((a) => a.index === idx + 1 && (a.clipUrl || a.imageUrl));
    return Boolean(sc.media_path || hasExisting);
  };

  const attachedCount = script.scenes.filter((sc, idx) => sceneHasClip(sc, idx)).length;
  const nextMissingIdx = script.scenes.findIndex((sc, idx) => !sceneHasClip(sc, idx));

  const copyPrompt = async (idx: number) => {
    const text = prompts[idx];
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      onSelectScene(idx);
      toast.ok(`Copied Scene ${idx + 1}/${script.scenes.length} prompt — paste into a new Gemini Web / Flow prompt`);
      setTimeout(() => setCopiedIdx((cur) => (cur === idx ? null : cur)), 2000);
    } catch {
      toast.bad("Could not copy to clipboard");
    }
  };

  const handleUpload = async (idx: number, picked: File | File[] | null) => {
    const file = Array.isArray(picked) ? picked[0] : picked;
    if (!file) return;
    setUploadingIdx(idx);
    try {
      const res = await upload.mutateAsync(file);
      onUpdateScene(idx, { media_path: res.file });
      toast.ok(`Attached ${res.name} to Scene ${idx + 1}`);
      // Auto-advance selection to the next scene that still needs a clip
      const next = script.scenes.findIndex((sc, i) => i > idx && !sceneHasClip(sc, i));
      if (next >= 0) onSelectScene(next);
    } catch {
    } finally {
      setUploadingIdx(null);
    }
  };

  const handleBulkUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const sorted = Array.from(files).sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    const missingIndices = script.scenes
      .map((sc, idx) => (sceneHasClip(sc, idx) ? -1 : idx))
      .filter((idx) => idx >= 0);
    const targets = missingIndices.length > 0 ? missingIndices : script.scenes.map((_, idx) => idx);
    const count = Math.min(sorted.length, targets.length);
    setBulkUploading(true);
    try {
      for (let i = 0; i < count; i++) {
        const res = await upload.mutateAsync(sorted[i]!);
        onUpdateScene(targets[i]!, { media_path: res.file });
      }
      toast.ok(`Attached ${count} clip${count === 1 ? "" : "s"} to Scenes ${targets.slice(0, count).map((i) => i + 1).join(", ")}`);
    } catch {
    } finally {
      setBulkUploading(false);
      if (bulkInputRef.current) bulkInputRef.current.value = "";
    }
  };

  return (
    <div {...stylex.props(s.shell)}>
      <div {...stylex.props(s.header)}>
        <HStack justify="between" align="center" wrap="wrap" gap={2}>
          <HStack gap={2} align="center" wrap="wrap">
            <Sparkles size={15} style={{ color: "var(--studio-emerald)" }} />
            <Text size="sm" weight="medium">
              Gemini Subscription Clip Studio — {script.scenes.length} separate clips ($0 API)
            </Text>
            <Badge
              label={`${attachedCount}/${script.scenes.length} clips ready`}
              variant={attachedCount === script.scenes.length ? "success" : "warning"}
            />
          </HStack>
          <HStack gap={2} wrap="wrap">
            <a href="https://gemini.google.com/app" target="_blank" rel="noreferrer" {...stylex.props(s.extLink)}>
              Open Gemini Web <ExternalLink size={12} />
            </a>
            <a href="https://labs.google/fx/tools/flow" target="_blank" rel="noreferrer" {...stylex.props(s.extLink)}>
              Open Google Flow <ExternalLink size={12} />
            </a>
            {nextMissingIdx >= 0 && (
              <Button
                label={
                  copiedIdx === nextMissingIdx
                    ? `Copied Scene ${nextMissingIdx + 1}`
                    : `Copy Next Prompt (Scene ${nextMissingIdx + 1}/${script.scenes.length})`
                }
                size="sm"
                variant="primary"
                icon={copiedIdx === nextMissingIdx ? <Check size={13} /> : <Copy size={13} />}
                onClick={() => void copyPrompt(nextMissingIdx)}
              />
            )}
            <Button
              label={bulkUploading ? "Uploading…" : "Bulk attach MP4s"}
              size="sm"
              variant="secondary"
              icon={<Upload size={13} />}
              isDisabled={bulkUploading}
              onClick={() => bulkInputRef.current?.click()}
            />
            <input
              ref={bulkInputRef}
              type="file"
              multiple
              accept="video/mp4,video/quicktime,video/webm,image/jpeg,image/png,image/webp"
              style={{ display: "none" }}
              onChange={(e) => void handleBulkUpload(e.target.files)}
            />
          </HStack>
        </HStack>

        <div {...stylex.props(s.tipBox)}>
          <AlertTriangle size={14} style={{ color: "var(--studio-accent)", marginTop: 2, flexShrink: 0 }} />
          <Text size="sm" color="secondary">
            <strong>Send 1 scene prompt at a time</strong> — Gemini Web / Flow generates one ~8s clip per message. Generate{" "}
            <strong>{script.scenes.length} separate clips</strong> (one for each scene card below), then download them into the watched folder or attach them below.
          </Text>
        </div>
      </div>

      {/* Auto-Import Watch Folder + Connector API bar */}
      <div {...stylex.props(s.watcherBar)}>
        <HStack justify="between" align="center" wrap="wrap" gap={2}>
          <HStack gap={2} align="center" wrap="wrap">
            <FolderSync size={14} style={{ color: isWatchingThis ? "var(--studio-emerald)" : "var(--color-text-secondary)" }} />
            <Text size="sm" weight="medium">
              Auto-Import Watch Folder
            </Text>
            {isWatchingThis ? (
              <Badge
                label={
                  nextMissingIdx >= 0
                    ? `Watching — next download → Scene ${nextMissingIdx + 1}`
                    : "Watching — all scenes have clips"
                }
                variant="success"
              />
            ) : (
              <Badge label="Off" variant="neutral" />
            )}
            {watcher?.lastImported && isWatchingThis && (
              <Text size="sm" color="secondary">
                Last: {watcher.lastImported.fileName} → Scene {watcher.lastImported.sceneIndex}
              </Text>
            )}
          </HStack>
          <Button
            label={showApiInfo ? "Hide Connector API" : "Connector API"}
            size="sm"
            variant="ghost"
            icon={<Plug size={13} />}
            onClick={() => setShowApiInfo((v) => !v)}
          />
        </HStack>

        <HStack gap={2} align="end" wrap="wrap">
          <div style={{ flex: 1, minWidth: 240 }}>
            <TextInput
              label="Folder to watch for newly downloaded clips (existing files are ignored)"
              value={effectiveFolder}
              onChange={setFolderInput}
              isDisabled={isWatchingThis}
              placeholder="~/Downloads/faceless-clips"
              width="100%"
            />
          </div>
          {!isWatchingThis && (
            <Button
              label="Use ~/Downloads"
              size="sm"
              variant="ghost"
              onClick={() => setFolderInput("~/Downloads")}
            />
          )}
          <Button
            label={isWatchingThis ? "Stop Watching" : "Start Auto-Import"}
            size="sm"
            variant={isWatchingThis ? "secondary" : "primary"}
            icon={isWatchingThis ? <Square size={13} /> : <FolderSync size={13} />}
            isLoading={startWatcher.isPending || stopWatcher.isPending}
            onClick={() => void toggleWatcher()}
          />
        </HStack>

        {showApiInfo && (
          <pre {...stylex.props(s.promptBox)}>
            {storyboardId
              ? `# Pull all scene prompts & missing scenes:\ncurl -s ${window.location.origin}/api/storyboards/${storyboardId}/prompts\n\n# Push a generated clip back into Scene 1 (updates UI live):\ncurl -X POST -F "file=@scene_01.mp4" ${window.location.origin}/api/storyboards/${storyboardId}/scenes/1/clip`
              : "# Save this storyboard first to get its Connector API endpoints."}
          </pre>
        )}
      </div>

      {allUsedModels.length > 0 && (
        <div {...stylex.props(s.modelsBar)}>
          <Text size="sm" color="secondary">
            Reference portraits (attach in Gemini Web / Flow for character consistency):
          </Text>
          {allUsedModels.map((m) => (
            <a
              key={m.id}
              href={api.modelPhotoUrl(m)}
              download={`${m.id}.jpg`}
              {...stylex.props(s.modelChip)}
            >
              <img src={api.modelPhotoUrl(m)} alt={m.name} {...stylex.props(s.avatar)} />
              <Text size="sm" weight="medium">
                {m.name}
              </Text>
              <Download size={12} />
            </a>
          ))}
        </div>
      )}

      <div {...stylex.props(s.list)}>
        {script.scenes.map((sc, idx) => {
          const hasClip = sceneHasClip(sc, idx);
          const dur = assets?.voice?.sceneDurations?.[idx] ?? sc.duration_estimate ?? null;
          const overVeoCap = dur !== null && dur > VEO_CAP_SEC;
          const prompt = prompts[idx] ?? "";
          return (
            <div
              key={sc.index}
              {...stylex.props(s.sceneCard, idx === selectedIdx && s.sceneCardActive)}
              onClick={() => onSelectScene(idx)}
            >
              <HStack justify="between" align="center" wrap="wrap" gap={2}>
                <HStack gap={2} align="center" wrap="wrap">
                  <Text size="sm" weight="medium">
                    Clip {idx + 1} of {script.scenes.length}
                  </Text>
                  <Badge label={sc.speaker || "Narrator"} variant="neutral" />
                  {dur !== null && (
                    <Text size="sm" color="secondary">
                      <Film size={11} style={{ display: "inline", verticalAlign: "-1px", marginRight: 3 }} />
                      {dur.toFixed(1)}s
                    </Text>
                  )}
                  {overVeoCap && (
                    <Badge label={`> 8s Veo cap (will loop to fit)`} variant="info" />
                  )}
                  <Badge
                    label={sc.media_path ? "Uploaded clip" : hasClip ? "Existing clip on disk" : "Needs clip"}
                    variant={hasClip ? "success" : "warning"}
                  />
                </HStack>
                <Button
                  label={copiedIdx === idx ? "Copied" : `Copy Scene ${idx + 1} Prompt`}
                  size="sm"
                  variant={idx === nextMissingIdx ? "primary" : "secondary"}
                  icon={copiedIdx === idx ? <Check size={13} /> : <Copy size={13} />}
                  onClick={(e) => {
                    e?.stopPropagation?.();
                    void copyPrompt(idx);
                  }}
                />
              </HStack>

              <pre {...stylex.props(s.promptBox)}>{prompt}</pre>

              <HStack gap={2} align="end" wrap="wrap">
                <div style={{ flex: 1, minWidth: 220 }}>
                  <FileInput
                    label={sc.media_path ? `Attached: ${sc.media_path} (drop another to replace)` : `Attach Clip ${idx + 1} (MP4 / image) from Gemini Web`}
                    accept="video/mp4,video/quicktime,video/webm,image/jpeg,image/png,image/webp"
                    value={null}
                    isDisabled={uploadingIdx === idx}
                    onChange={(picked) => void handleUpload(idx, picked)}
                  />
                </div>
                {sc.media_path && (
                  <Button
                    label="Clear"
                    size="sm"
                    variant="ghost"
                    icon={<Trash2 size={13} />}
                    onClick={(e) => {
                      e?.stopPropagation?.();
                      onUpdateScene(idx, { media_path: null });
                    }}
                  />
                )}
              </HStack>
            </div>
          );
        })}
      </div>
    </div>
  );
}
