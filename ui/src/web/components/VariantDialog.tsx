import { Button } from "@astryxdesign/core/Button";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { HStack } from "@astryxdesign/core/HStack";
import { Selector } from "@astryxdesign/core/Selector";
import { Switch } from "@astryxdesign/core/Switch";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { useState } from "react";
import { FLOW_CONFIGS, FLOW_ORDER, type FlowId } from "../flowConfig";

const s = stylex.create({
  group: {
    padding: "var(--spacing-3)",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-surface)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-3)",
  },
});

export type CarryForwardOptions = {
  visuals: boolean;
  audio: boolean;
  subtitles: boolean;
};

type CreateProps = {
  mode: "create";
  initialName: string;
  initialVariantLabel: string;
  initialFlow: FlowId;
  hasVisuals: boolean;
  hasAudio: boolean;
  busy: boolean;
  onClose: () => void;
  onSubmit: (data: { name: string; variantLabel: string; flow: FlowId; carryForward: CarryForwardOptions }) => void;
};

type RenameProps = {
  mode: "rename";
  initialName: string;
  initialVariantLabel: string;
  busy: boolean;
  onClose: () => void;
  onSubmit: (data: { name: string; variantLabel: string }) => void;
};

/** Modal for creating a new storyboard variant (with carry-forward asset choices) or renaming an existing one. */
export function VariantDialog(props: CreateProps | RenameProps) {
  const [name, setName] = useState(props.initialName);
  const [variantLabel, setVariantLabel] = useState(
    props.mode === "create"
      ? props.initialVariantLabel
        ? `${props.initialVariantLabel} copy`
        : ""
      : props.initialVariantLabel,
  );
  const [flow, setFlow] = useState<FlowId>(props.mode === "create" ? props.initialFlow : "faceless");
  const [carryVisuals, setCarryVisuals] = useState(true);
  const [carryAudio, setCarryAudio] = useState(true);
  const [carrySubtitles, setCarrySubtitles] = useState(true);

  const trimmedName = name.trim();
  const trimmedLabel = variantLabel.trim();
  const canSubmit =
    !props.busy &&
    trimmedName.length > 0 &&
    (props.mode === "rename" || trimmedLabel.length > 0);

  const close = (open: boolean) => {
    if (!open && !props.busy) props.onClose();
  };

  return (
    <Dialog isOpen onOpenChange={close} purpose="form" width={520}>
      <DialogHeader
        title={props.mode === "create" ? "Copy Project" : "Rename Project"}
        onOpenChange={close}
      />
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!canSubmit) return;
          if (props.mode === "create") {
            props.onSubmit({
              name: trimmedName,
              variantLabel: trimmedLabel,
              flow,
              carryForward: {
                visuals: carryVisuals,
                audio: carryAudio,
                subtitles: carrySubtitles,
              },
            });
          } else {
            props.onSubmit({
              name: trimmedName,
              variantLabel: trimmedLabel,
            });
          }
        }}
      >
        <VStack gap={4} paddingInline={4} paddingBlockEnd={4}>
          <TextInput
            label="Copy label"
            hasAutoFocus
            value={variantLabel}
            onChange={setVariantLabel}
            placeholder={props.mode === "create" ? "e.g. Hindi dub, No subtitles, Blender 3D cut" : "Optional label"}
            width="100%"
          />

          <TextInput
            label="Project title"
            value={name}
            onChange={setName}
            placeholder="Project title"
            width="100%"
          />

          {props.mode === "create" && (
            <Selector
              label="Flow"
              options={FLOW_ORDER.map((id) => ({ value: id, label: FLOW_CONFIGS[id].label.replace(/^Path \d+ · /, "") }))}
              value={flow}
              onChange={(v) => v && setFlow(v as FlowId)}
            />
          )}

          {props.mode === "create" && (
            <div {...stylex.props(s.group)}>
              <VStack gap={0}>
                <Text size="sm" weight="medium">
                  Carry forward into this copy
                </Text>
                <Text size="sm" color="secondary">
                  Choose which existing assets and settings to keep from the current project.
                </Text>
              </VStack>

              <Switch
                label={
                  props.hasVisuals
                    ? "Scene visuals & clips (reuse existing clips at $0)"
                    : "Scene visuals & clips (keep attached clips / prompts)"
                }
                value={carryVisuals}
                onChange={setCarryVisuals}
                labelPosition="start"
                labelSpacing="spread"
                width="100%"
              />

              <Switch
                label={
                  props.hasAudio
                    ? "Voiceover & audio (turn off for a new language or voice)"
                    : "Voiceover & audio settings"
                }
                value={carryAudio}
                onChange={setCarryAudio}
                labelPosition="start"
                labelSpacing="spread"
                width="100%"
              />

              <Switch
                label="Subtitle settings (style, placement, on/off)"
                value={carrySubtitles}
                onChange={setCarrySubtitles}
                labelPosition="start"
                labelSpacing="spread"
                width="100%"
              />
            </div>
          )}

          <HStack justify="end" gap={2}>
            <Button label="Cancel" variant="secondary" isDisabled={props.busy} onClick={props.onClose} />
            <Button
              label={props.mode === "create" ? "Create Copy" : "Save Name"}
              type="submit"
              variant="primary"
              isDisabled={!canSubmit}
              isLoading={props.busy}
            />
          </HStack>
        </VStack>
      </form>
    </Dialog>
  );
}
