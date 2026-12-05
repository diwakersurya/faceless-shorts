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
import { type FlowControls, getFlowConfig } from "../flowConfig";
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
  flowControls?: FlowControls;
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
  flowControls,
  knownModels = [],
  reelFeaturing = [],
  onChange,
  onRegenerateNow,
}: Props) {
  const upload = useUploadFile();
  const effectiveVe = scene.video_engine || defaultVideoEngine;
  const controls = flowControls ?? getFlowConfig(effectiveVe).controls;
  const isStickman = controls.showStickSceneControls && effectiveVe === "stickman";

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

      {(controls.showSpeakerField || controls.showCameraMotion) && (
        <Grid columns={controls.showSpeakerField && controls.showCameraMotion ? 2 : 1} gap={3}>
          {controls.showSpeakerField && (
            <TextInput
              label="Character"
              value={scene.speaker || "Narrator"}
              onChange={(speaker) => onChange({ speaker: speaker || "Narrator" })}
              placeholder="e.g. Narrator, Kid, Mom"
            />
          )}
          {controls.showCameraMotion && (
            <Selector
              label="Camera movement"
              options={options.motions}
              value={scene.motion || "punch_zoom_in"}
              onChange={(motion) => motion && onChange({ motion })}
            />
          )}
        </Grid>
      )}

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

      {controls.showSceneModelsOverride && knownModels.length > 0 && (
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
          <Selector
            label="Background scene"
            options={[
              { value: "none", label: "Clean Paper" },
              { value: "office", label: "Office / Desk" },
              { value: "home", label: "Cozy Home" },
              { value: "cafe", label: "Cafe / Chai Shop" },
              { value: "park", label: "Park / Outdoors" },
              { value: "street", label: "City Street" },
              { value: "school", label: "Classroom / Chalkboard" },
              { value: "stage", label: "Stage / Spotlight" },
              { value: "gym", label: "Gym / Workout" },
              { value: "hospital", label: "Clinic / Hospital" },
              { value: "kitchen", label: "Kitchen" },
              { value: "night", label: "Night Sky" },
              { value: "beach", label: "Beach / Ocean" },
              { value: "mountains", label: "Mountains" },
              { value: "space", label: "Outer Space" },
              { value: "shop", label: "Storefront / Market" },
            ]}
            value={scene.stick?.background || "none"}
            onChange={(bg) => onChange({ stick: { ...(scene.stick ?? {}), background: bg || "none" } })}
          />
          <TextInput
            label="Scene objects / props (comma-separated)"
            value={(scene.stick?.objects ?? scene.stick?.props ?? []).join(", ")}
            onChange={(raw) => {
              const list = raw.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
              onChange({ stick: { ...(scene.stick ?? {}), objects: list.length ? list : undefined } });
            }}
            placeholder="e.g. cup, laptop, scooter, clock"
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
