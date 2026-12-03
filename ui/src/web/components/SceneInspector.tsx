import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { FileInput } from "@astryxdesign/core/FileInput";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { MultiSelector } from "@astryxdesign/core/MultiSelector";
import { Selector } from "@astryxdesign/core/Selector";
import { Text } from "@astryxdesign/core/Text";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { RefreshCw } from "lucide-react";
import type { SceneDraft } from "../../shared/schema";
import type { MyModel, Options } from "../api";
import { useUploadFile } from "../queries";
import { toast } from "../toast";

type Props = {
  options: Options;
  scene: SceneDraft;
  sceneIndex: number;
  defaultVideoEngine: string;
  hasGeneratedVisual: boolean;
  busy: boolean;
  showVisualControls?: boolean;
  knownModels?: MyModel[];
  reelFeaturing?: string[];
  onChange: (patch: Partial<SceneDraft>) => void;
  onRegenerateNow: () => void;
};

/** Focused scene editor for the selected scene on the timeline. */
export function SceneInspector({
  options,
  scene,
  sceneIndex,
  defaultVideoEngine,
  hasGeneratedVisual,
  busy,
  showVisualControls = false,
  knownModels = [],
  reelFeaturing = [],
  onChange,
  onRegenerateNow,
}: Props) {
  const upload = useUploadFile();
  const effectiveVe = scene.video_engine || defaultVideoEngine;
  const isStickman = effectiveVe === "stickman";

  const uploadMedia = async (picked: File | File[] | null) => {
    const file = Array.isArray(picked) ? picked[0] : picked;
    if (!file) return;
    try {
      const res = await upload.mutateAsync(file);
      onChange({ media_path: res.file });
      toast.ok(`Attached ${res.name} to Scene ${sceneIndex + 1}`);
    } catch {}
  };

  return (
    <VStack gap={3}>
      <HStack justify="between" align="center" gap={2}>
        <HStack gap={2} align="center">
          <Text weight="medium">Scene {sceneIndex + 1}</Text>
          {scene.media_path && <Badge label="Custom clip" variant="success" />}
        </HStack>
        {showVisualControls && (
          <Button
            label={hasGeneratedVisual ? `Regenerate Scene ${sceneIndex + 1}` : `Generate Scene ${sceneIndex + 1}`}
            size="sm"
            variant="secondary"
            icon={<RefreshCw size={14} />}
            isDisabled={busy}
            onClick={onRegenerateNow}
          />
        )}
      </HStack>

      <Grid columns={2} gap={3}>
        <TextInput
          label="Character"
          value={scene.speaker || "Narrator"}
          onChange={(speaker) => onChange({ speaker: speaker || "Narrator" })}
          placeholder="e.g. Narrator, Kid, Mom"
        />
        <Selector
          label="Camera movement"
          options={options.motions}
          value={scene.motion || "punch_zoom_in"}
          onChange={(motion) => motion && onChange({ motion })}
          isDisabled={effectiveVe !== "none"}
          description={effectiveVe !== "none" ? "Still-image Ken Burns only (video clips use their own motion)" : undefined}
        />
      </Grid>

      <TextArea
        label="Dialogue"
        value={scene.text}
        onChange={(text) => onChange({ text })}
        placeholder="What this character says in this scene…"
        rows={3}
      />

      <TextArea
        label="Scene visual"
        value={scene.visual_prompt}
        onChange={(visual_prompt) => onChange({ visual_prompt })}
        placeholder="Describe what happens on screen in this shot…"
        rows={2}
      />

      {knownModels.length > 0 && (
        <MultiSelector
          label="Models in this scene (optional override)"
          isOptional
          options={knownModels.map((m) => ({
            value: m.id,
            label: m.name,
            disabled:
              (scene.featuring?.length ?? 0) >= options.myModels.maxFeatured &&
              !(scene.featuring ?? []).includes(m.id),
          }))}
          value={scene.featuring ?? []}
          onChange={(ids) => onChange({ featuring: ids.length > 0 ? ids : null })}
          placeholder={
            reelFeaturing.length > 0
              ? `Inherits reel cast (${reelFeaturing
                  .map((id) => knownModels.find((m) => m.id === id)?.name ?? id)
                  .join(", ")})`
              : "None"
          }
          triggerDisplay="badges"
          hasClear
        />
      )}

      {isStickman && (
        <Grid columns={2} gap={3}>
          <Selector
            label="Stickman action"
            options={[{ value: "__auto__", label: "Auto from text" }, ...options.stickActions]}
            value={scene.stick?.action || "__auto__"}
            onChange={(val) => onChange({ stick: { ...(scene.stick ?? {}), action: val && val !== "__auto__" ? val : undefined } })}
          />
          <Selector
            label="Main character"
            options={[{ value: "__auto__", label: "Auto (Classic / model)" }, ...(options.stickCharacters ?? [])]}
            value={scene.stick?.character || "__auto__"}
            onChange={(val) => onChange({ stick: { ...(scene.stick ?? {}), character: val && val !== "__auto__" ? val : undefined } })}
          />
          <Selector
            label="Second figure"
            options={[{ value: "__none__", label: "None" }, ...options.stickActions]}
            value={scene.stick?.other || "__none__"}
            onChange={(val) => onChange({ stick: { ...(scene.stick ?? {}), other: val && val !== "__none__" ? val : undefined } })}
          />
          <Selector
            label="Second character"
            options={[{ value: "__auto__", label: "Auto (Classic / model)" }, ...(options.stickCharacters ?? [])]}
            value={scene.stick?.other_character || "__auto__"}
            onChange={(val) => onChange({ stick: { ...(scene.stick ?? {}), other_character: val && val !== "__auto__" ? val : undefined } })}
          />
          <TextInput
            label="Speech bubble"
            value={scene.stick?.bubble || ""}
            onChange={(bubble) => onChange({ stick: { ...(scene.stick ?? {}), bubble: bubble || undefined } })}
            placeholder="e.g. ?, !, NO"
          />
          <TextInput
            label="Top headline"
            value={scene.stick?.headline || ""}
            onChange={(headline) => onChange({ stick: { ...(scene.stick ?? {}), headline: headline || undefined } })}
            placeholder="Short headline"
          />
        </Grid>
      )}

      {showVisualControls && (
        <HStack gap={2} align="end">
          <FileInput
            label="Or upload your own clip / image for this scene"
            accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"
            value={null}
            onChange={uploadMedia}
          />
          {scene.media_path && <Button label="Clear" size="sm" variant="ghost" onClick={() => onChange({ media_path: null })} />}
        </HStack>
      )}
    </VStack>
  );
}
