import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { AspectRatio } from "@astryxdesign/core/AspectRatio";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { FileInput } from "@astryxdesign/core/FileInput";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { Selector } from "@astryxdesign/core/Selector";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Clapperboard, ImageIcon, Plus, RefreshCw, Sparkles, Trash2, Upload, Users, Wand2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { modelFields } from "../../shared/schema";
import { type MyModel, type Options, api } from "../api";
import { useAddModel, useDeleteModel, useEditModel, useGenerateModel, useMyModels, useReplaceModelPhoto } from "../queries";
import { modelPath, parseModelParam } from "../route";
import { VoicePreviewButton } from "./VoicePreviewButton";

const NARROW = "@media (max-width: 920px)";
const PHOTO_TYPES = "image/jpeg,image/png,image/webp";
const MAX_PHOTO = 20_000_000;

const s = stylex.create({
  shell: {
    display: "grid",
    gridTemplateColumns: { default: "300px minmax(0, 1fr)", [NARROW]: "minmax(0, 1fr)" },
    gap: "var(--spacing-4)",
    alignItems: "start",
  },
  editorGrid: {
    display: "grid",
    gridTemplateColumns: { default: "260px minmax(0, 1fr)", [NARROW]: "minmax(0, 1fr)" },
    gap: "var(--spacing-4)",
    alignItems: "start",
  },
  rosterList: {
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
    maxHeight: { default: "72vh", [NARROW]: "none" },
    overflowY: "auto",
  },
  rosterItem: {
    display: "flex",
    alignItems: "center",
    gap: "var(--spacing-3)",
    width: "100%",
    padding: "var(--spacing-2)",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card)",
    cursor: "pointer",
    textAlign: "left",
    transition: "border-color 140ms ease, box-shadow 140ms ease",
  },
  rosterItemActive: {
    borderColor: "var(--studio-accent)",
    boxShadow: "0 0 0 2px var(--studio-accent-soft)",
  },
  rosterThumb: {
    width: 48,
    height: 48,
    borderRadius: "var(--radius-element)",
    objectFit: "cover",
    objectPosition: "top",
    flexShrink: 0,
    backgroundColor: "#141414",
  },
  rosterMeta: {
    minWidth: 0,
    flex: 1,
    display: "flex",
    flexDirection: "column",
    gap: 2,
  },
  portraitBox: {
    position: "relative",
    width: "100%",
    height: "100%",
    borderRadius: "var(--radius-element)",
    overflow: "hidden",
    backgroundColor: "#141414",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
  },
  portraitImg: {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    objectPosition: "top",
    display: "block",
  },
  portraitEmpty: {
    width: "100%",
    height: "100%",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: "var(--spacing-2)",
    padding: "var(--spacing-4)",
    textAlign: "center",
    color: "var(--color-text-secondary)",
    backgroundColor: "var(--color-background-surface)",
  },
  portraitBusy: {
    position: "absolute",
    inset: 0,
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: "var(--spacing-2)",
    backgroundColor: "rgba(18, 18, 18, 0.72)",
    color: "#ffffff",
    backdropFilter: "blur(4px)",
    padding: "var(--spacing-3)",
    textAlign: "center",
  },
  sectionIcon: {
    width: 28,
    height: 28,
    borderRadius: 8,
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    backgroundColor: "var(--studio-accent-soft)",
    color: "var(--studio-accent)",
  },
  refineBox: {
    padding: "var(--spacing-3)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-surface)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
  },
});

const kindLabel = (options: Options, kind: string) => options.myModels.kinds.find((k) => k.value === kind)?.label ?? kind;

function buildVoiceChoices(options: Options) {
  const seen = new Set<string>();
  const out: { value: string; label: string; description?: string }[] = [{ value: "", label: "Auto-cast per reel" }];
  for (const v of options.gemini.voices) {
    if (seen.has(v.value)) continue;
    seen.add(v.value);
    out.push({ value: v.value, label: `${v.label} (Gemini)`, description: v.description ?? undefined });
  }
  for (const v of options.voices) {
    if (seen.has(v.value)) continue;
    seen.add(v.value);
    out.push({ value: v.value, label: `${v.label} (Edge)`, description: v.description ?? undefined });
  }
  return out;
}

function ModelRosterRow({
  model,
  options,
  active,
  onSelect,
}: {
  model: MyModel;
  options: Options;
  active: boolean;
  onSelect: () => void;
}) {
  return (
    <button type="button" {...stylex.props(s.rosterItem, active && s.rosterItemActive)} onClick={onSelect}>
      <img {...stylex.props(s.rosterThumb)} src={api.modelPhotoUrl(model)} alt={model.name} loading="lazy" />
      <div {...stylex.props(s.rosterMeta)}>
        <HStack justify="between" align="center" gap={1}>
          <Text weight="medium" maxLines={1}>
            {model.name}
          </Text>
          {model.source === "ai" && <Badge label="AI" variant="info" />}
        </HStack>
        <Text size="sm" color="secondary" maxLines={1}>
          {kindLabel(options, model.kind)}
          {model.style ? ` · ${model.style}` : ""}
        </Text>
      </div>
    </button>
  );
}

function ModelSheetForm({
  options,
  folder,
  model,
  onSaved,
  onDeleted,
  onUseInReel,
  onOpenSettings,
}: {
  options: Options;
  folder: string | undefined;
  model: MyModel | null;
  onSaved: (saved: MyModel) => void;
  onDeleted: () => void;
  onUseInReel: (model: MyModel) => void;
  onOpenSettings: () => void;
}) {
  const rules = options.myModels;
  const canAi = Boolean(rules.canGenerateWithAi ?? options.gemini.configured);
  const add = useAddModel();
  const generate = useGenerateModel();
  const edit = useEditModel();
  const replacePhoto = useReplaceModelPhoto();
  const remove = useDeleteModel();

  const [createMode, setCreateMode] = useState<"ai" | "upload">(canAi ? "ai" : "upload");
  const [name, setName] = useState(model?.name ?? "");
  const [kind, setKind] = useState(model?.kind ?? rules.kinds[0]?.value ?? "man");
  const [style, setStyle] = useState(model?.style ?? "");
  const [description, setDescription] = useState(model?.description ?? "");
  const [personality, setPersonality] = useState(model?.personality ?? "");
  const [defaultVoice, setDefaultVoice] = useState(model?.defaultVoice ?? "");
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [refinePrompt, setRefinePrompt] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const parsed = modelFields(rules).safeParse({ name, kind, description, style, personality, defaultVoice });
  const problem = (field: string) => (parsed.success ? undefined : parsed.error.issues.find((i) => i.path[0] === field)?.message);

  const busy = add.isPending || generate.isPending || edit.isPending || replacePhoto.isPending || remove.isPending;
  const aiWorking = generate.isPending || (edit.isPending && Boolean(edit.variables?.fields.regenerate || edit.variables?.fields.editPrompt));
  const needsDescription = !model && createMode === "ai";
  const descriptionMissing = needsDescription && !description.trim();

  const canSubmit =
    parsed.success &&
    !busy &&
    (model !== null || (createMode === "ai" ? canAi && !descriptionMissing : photo !== null));

  const voiceChoices = buildVoiceChoices(options);
  const styleChoices = rules.styles ?? [
    { value: "", label: "Natural / Photorealistic" },
    { value: "3D animated", label: "3D Animated (Pixar-like)" },
    { value: "anime", label: "Anime / Cel-shaded" },
    { value: "cinematic", label: "Cinematic Film Still" },
    { value: "comic book", label: "Comic Book / Graphic Novel" },
  ];

  const isGeminiVoice = options.gemini.voices.some((v) => v.value === defaultVoice);
  const shownImage = preview ?? (model ? api.modelPhotoUrl(model) : null);

  const pickPhoto = (files: File | File[] | null) => {
    const file = Array.isArray(files) ? (files[0] ?? null) : files;
    if (preview) URL.revokeObjectURL(preview);
    setPhoto(file);
    setPreview(file ? URL.createObjectURL(file) : null);
  };

  const handleSubmit = () => {
    if (!canSubmit || !parsed.success) return;
    if (model) {
      if (photo) {
        replacePhoto.mutate(
          { id: model.id, photo, fields: parsed.data },
          {
            onSuccess: (ans) => {
              pickPhoto(null);
              if (ans.changed) onSaved(ans.changed);
            },
          },
        );
      } else {
        edit.mutate(
          { id: model.id, fields: parsed.data },
          { onSuccess: (ans) => ans.changed && onSaved(ans.changed) },
        );
      }
      return;
    }
    if (createMode === "ai") {
      generate.mutate(parsed.data, { onSuccess: (ans) => ans.changed && onSaved(ans.changed) });
    } else if (photo) {
      add.mutate({ photo, fields: parsed.data }, { onSuccess: (ans) => ans.changed && onSaved(ans.changed) });
    }
  };

  const handleRefinePortrait = () => {
    if (!model || !parsed.success || !refinePrompt.trim() || busy || !canAi) return;
    edit.mutate(
      { id: model.id, fields: { ...parsed.data, editPrompt: refinePrompt.trim() } },
      {
        onSuccess: (ans) => {
          setRefinePrompt("");
          if (ans.changed) onSaved(ans.changed);
        },
      },
    );
  };

  const handleRegeneratePortrait = () => {
    if (!model || !parsed.success || !description.trim() || busy || !canAi) return;
    edit.mutate(
      { id: model.id, fields: { ...parsed.data, regenerate: true } },
      { onSuccess: (ans) => ans.changed && onSaved(ans.changed) },
    );
  };

  return (
    <Card padding={4}>
      <form action={handleSubmit}>
        <VStack gap={4}>
          <HStack justify="between" align="center" wrap="wrap" gap={2}>
            <HStack gap={2} align="center">
              <span {...stylex.props(s.sectionIcon)}>
                {model ? <Users size={15} /> : <Sparkles size={15} />}
              </span>
              <VStack gap={0}>
                <HStack gap={2} align="center">
                  <Heading level={3}>{model ? model.name : "New Character / Object Model"}</Heading>
                  {model && <Badge label={model.source === "ai" ? "AI generated" : "Photo"} variant={model.source === "ai" ? "info" : "neutral"} />}
                </HStack>
                <Text size="sm" color="secondary">
                  {model
                    ? "Reuse this model across storylines and multipart reels. Changes automatically apply to future scenes."
                    : "Describe a character or object and let AI generate a reusable reference portrait, or upload a photo."}
                </Text>
              </VStack>
            </HStack>
            {model && (
              <HStack gap={2}>
                <Button label="Use in New Reel" variant="primary" size="sm" icon={<Clapperboard size={14} />} onClick={() => onUseInReel(model)} isDisabled={busy} />
                <Button label="Delete" variant="ghost" size="sm" icon={<Trash2 size={14} />} onClick={() => setConfirmDelete(true)} isDisabled={busy} />
              </HStack>
            )}
          </HStack>

          {!model && (
            <SegmentedControl
              label="Creation method"
              layout="fill"
              value={createMode}
              onChange={(v) => setCreateMode(v === "upload" ? "upload" : "ai")}
            >
              <SegmentedControlItem value="ai" label="Create with AI from description" />
              <SegmentedControlItem value="upload" label="Upload reference photo" />
            </SegmentedControl>
          )}

          {!canAi && (createMode === "ai" || model) && (
            <HStack justify="between" align="center" wrap="wrap" gap={2}>
              <Text size="sm" color="secondary">
                AI portrait creation &amp; refinement requires a Gemini API key in Preferences.
              </Text>
              <Button label="Open Preferences" size="sm" variant="secondary" onClick={onOpenSettings} />
            </HStack>
          )}

          <div {...stylex.props(s.editorGrid)}>
            {/* Left column: Reference Portrait Studio */}
            <VStack gap={3}>
              <AspectRatio ratio={3 / 4}>
                <div {...stylex.props(s.portraitBox)}>
                  {shownImage ? (
                    <img {...stylex.props(s.portraitImg)} src={shownImage} alt={name || "Model portrait"} />
                  ) : (
                    <div {...stylex.props(s.portraitEmpty)}>
                      {createMode === "ai" ? <Sparkles size={28} /> : <ImageIcon size={28} />}
                      <Text size="sm" color="secondary">
                        {createMode === "ai"
                          ? "Describe the character on the right and click Generate Model with AI."
                          : "Upload a clear chest-up photo of one person or object."}
                      </Text>
                    </div>
                  )}
                  {aiWorking && (
                    <div {...stylex.props(s.portraitBusy)}>
                      <Sparkles size={22} />
                      <Text size="sm" weight="medium">
                        Generating studio portrait…
                      </Text>
                    </div>
                  )}
                </div>
              </AspectRatio>

              {!model && createMode === "upload" && (
                <FileInput
                  label="Reference photo"
                  value={photo}
                  onChange={pickPhoto}
                  accept={PHOTO_TYPES}
                  maxSize={MAX_PHOTO}
                  mode={photo ? "input" : "dropzone"}
                  isRequired
                />
              )}

              {model && (
                <div {...stylex.props(s.refineBox)}>
                  <VStack gap={2}>
                    <Text size="sm" weight="medium">
                      AI Portrait Studio
                    </Text>
                    <TextInput
                      label="Refine look"
                      isLabelHidden
                      value={refinePrompt}
                      onChange={setRefinePrompt}
                      placeholder="e.g. add round glasses, warmer smile…"
                      isDisabled={busy || !canAi}
                    />
                    <HStack gap={2} wrap="wrap">
                      <Button
                        label="Refine"
                        size="sm"
                        variant="secondary"
                        icon={<Wand2 size={13} />}
                        isDisabled={!canAi || !refinePrompt.trim() || busy}
                        isLoading={edit.isPending && Boolean(edit.variables?.fields.editPrompt)}
                        onClick={handleRefinePortrait}
                      />
                      <Button
                        label="Regenerate"
                        size="sm"
                        variant="ghost"
                        icon={<RefreshCw size={13} />}
                        tooltip={!description.trim() ? "Add a description first" : "Generate a fresh portrait from the description & style"}
                        isDisabled={!canAi || !description.trim() || busy}
                        isLoading={edit.isPending && Boolean(edit.variables?.fields.regenerate)}
                        onClick={handleRegeneratePortrait}
                      />
                    </HStack>
                    <FileInput
                      label="Or replace with a photo"
                      value={photo}
                      onChange={pickPhoto}
                      accept={PHOTO_TYPES}
                      maxSize={MAX_PHOTO}
                      mode="input"
                    />
                  </VStack>
                </div>
              )}
            </VStack>

            {/* Right column: Identity & Continuity Sheet */}
            <VStack gap={3}>
              <Grid columns={2} gap={3}>
                <TextInput
                  label="Name"
                  value={name}
                  onChange={setName}
                  placeholder="e.g. Detective Maya, Ravi"
                  autoComplete="off"
                  isRequired
                  status={name.trim() && problem("name") ? { type: "error", message: problem("name") } : undefined}
                />
                <Selector label="Kind" options={rules.kinds} value={kind} onChange={(v) => v && setKind(v)} />
              </Grid>

              <Selector
                label="Visual style"
                options={styleChoices}
                value={style}
                onChange={(v) => setStyle(v ?? "")}
                description="Carried into both the reference portrait and every reel scene featuring this model."
              />

              <TextArea
                label="Appearance description"
                value={description}
                onChange={setDescription}
                rows={4}
                maxLength={rules.maxDescription}
                isRequired={needsDescription}
                placeholder="e.g. Late 20s South Asian woman with shoulder-length wavy black hair, round gold-rimmed glasses, wearing a terracotta trench coat over a cream turtleneck"
                description={
                  needsDescription
                    ? "Be specific about age, hair, outfit, and distinguishing features — AI uses this to create the portrait and keep scenes consistent."
                    : rules.describedByGemini
                      ? "Used by engines that cannot see the photo. Leave empty on upload and Gemini writes it for you."
                      : "Used by engines that cannot see the photo."
                }
                status={problem("description") ? { type: "error", message: problem("description") } : undefined}
              />

              <TextArea
                label="Personality & storyline notes"
                isOptional
                value={personality}
                onChange={setPersonality}
                rows={2}
                maxLength={rules.maxPersonality ?? 300}
                placeholder="e.g. Sharp, dryly humorous investigative journalist who always connects clues in unexpected ways"
                description="Guides the AI scriptwriter so this character stays consistent across Part 1, Part 2, and beyond."
                status={problem("personality") ? { type: "error", message: problem("personality") } : undefined}
              />

              <HStack gap={2} align="end">
                <div style={{ flex: 1 }}>
                  <Selector
                    label="Default voice (optional)"
                    options={voiceChoices}
                    value={defaultVoice}
                    onChange={(v) => setDefaultVoice(v ?? "")}
                    description="Automatically assigned to this character when you cast them in a reel."
                  />
                </div>
                {defaultVoice && (
                  <VoicePreviewButton
                    engine={isGeminiVoice ? "gemini" : "edge"}
                    voice={defaultVoice}
                    language={options.defaults.language}
                  />
                )}
              </HStack>

              {!model && folder && (
                <Text size="sm" color="secondary">
                  Saved locally in {folder}. Reference images are only sent to Gemini when you generate portraits or Gemini scenes.
                </Text>
              )}

              <HStack justify="end" gap={2}>
                <Button
                  label={
                    model
                      ? photo
                        ? "Save & Replace Photo"
                        : "Save Changes"
                      : createMode === "ai"
                        ? "Generate Model with AI"
                        : "Add Model"
                  }
                  type="submit"
                  variant="primary"
                  icon={model ? undefined : createMode === "ai" ? <Sparkles size={15} /> : <Upload size={15} />}
                  isDisabled={!canSubmit}
                  isLoading={add.isPending || generate.isPending || replacePhoto.isPending || (edit.isPending && !aiWorking)}
                />
              </HStack>
            </VStack>
          </div>
        </VStack>
      </form>

      <AlertDialog
        isOpen={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={`Delete ${model?.name ?? ""}?`}
        description="Its portrait and profile are removed from this computer. Already-rendered reels stay intact."
        cancelLabel="Cancel"
        actionLabel="Delete"
        isActionLoading={remove.isPending}
        onAction={() =>
          model &&
          remove.mutate(model.id, {
            onSuccess: () => {
              setConfirmDelete(false);
              onDeleted();
            },
          })
        }
      />
    </Card>
  );
}

/** Dedicated Models workspace: roster sidebar + full AI character/object model editor. */
export function ModelEditor({
  options,
  onUseInReel,
  onOpenSettings,
}: {
  options: Options;
  onUseInReel: (model: MyModel) => void;
  onOpenSettings: () => void;
}) {
  const { id: rawId } = useParams();
  const navigate = useNavigate();
  const selectedModelId = parseModelParam(rawId);
  const modelsQuery = useMyModels();
  const list = modelsQuery.data?.models;
  const folder = modelsQuery.data?.folder;
  const [creatingNew, setCreatingNew] = useState(false);
  const [search, setSearch] = useState("");

  const selectModel = (id: string | "new" | null) => {
    if (id === "new") {
      setCreatingNew(true);
      navigate(modelPath(null));
    } else {
      setCreatingNew(false);
      navigate(modelPath(id));
    }
  };

  const activeModel = creatingNew
    ? null
    : selectedModelId
      ? (list?.find((m) => m.id === selectedModelId) ?? list?.[0] ?? null)
      : (list?.[0] ?? null);

  const filtered = (list ?? []).filter((m) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return m.name.toLowerCase().includes(q) || m.description.toLowerCase().includes(q) || (m.style ?? "").toLowerCase().includes(q);
  });

  return (
    <VStack gap={4}>
      <HStack justify="between" align="center" wrap="wrap" gap={2}>
        <HStack gap={2} align="center">
          <Heading level={2}>Models Studio</Heading>
          {list && list.length > 0 && <Badge label={`${list.length}`} variant="neutral" />}
        </HStack>
        <Button label="New Model" variant="primary" size="sm" icon={<Plus size={14} />} onClick={() => selectModel("new")} />
      </HStack>

      <div {...stylex.props(s.shell)}>
        {/* Left Roster Sidebar */}
        <Card padding={3}>
          <VStack gap={3}>
            <HStack justify="between" align="center">
              <Text weight="medium">Your Cast &amp; Props</Text>
              <Button label="Create" size="sm" variant="ghost" icon={<Plus size={13} />} onClick={() => selectModel("new")} />
            </HStack>

            {(list?.length ?? 0) > 3 && (
              <TextInput label="Filter models" isLabelHidden value={search} onChange={setSearch} placeholder="Search models…" />
            )}

            {modelsQuery.isError ? (
              <Text size="sm" color="secondary">
                Could not load models: {modelsQuery.error.message}
              </Text>
            ) : !list ? (
              <VStack gap={2}>
                {[0, 1, 2].map((i) => (
                  <Skeleton key={i} index={i} height={64} />
                ))}
              </VStack>
            ) : list.length === 0 ? (
              <EmptyState
                icon={<Users size={28} />}
                title="No models yet"
                description="Describe a character or upload a photo to reuse them across multipart reels."
              />
            ) : (
              <div {...stylex.props(s.rosterList)}>
                {filtered.map((m) => (
                  <ModelRosterRow
                    key={m.id}
                    model={m}
                    options={options}
                    active={activeModel?.id === m.id}
                    onSelect={() => selectModel(m.id)}
                  />
                ))}
              </div>
            )}
          </VStack>
        </Card>

        {/* Right Dedicated Editor */}
        <ModelSheetForm
          key={activeModel ? `${activeModel.id}:${activeModel.updated ?? activeModel.created}` : "new"}
          options={options}
          folder={folder}
          model={activeModel}
          onSaved={(saved) => selectModel(saved.id)}
          onDeleted={() => selectModel(null)}
          onUseInReel={onUseInReel}
          onOpenSettings={onOpenSettings}
        />
      </div>
    </VStack>
  );
}
