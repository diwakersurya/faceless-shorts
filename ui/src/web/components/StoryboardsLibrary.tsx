import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Timestamp } from "@astryxdesign/core/Timestamp";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { BookOpen, CopyPlus, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import type { DraftScript } from "../../shared/schema";
import type { SavedStoryboard } from "../api";
import { FLOW_CONFIGS, FLOW_ORDER, type FlowId } from "../flowConfig";
import { useCreateStoryboard, useDeleteStoryboard, useStoryboards, useUpdateStoryboard } from "../queries";
import { studioPath } from "../route";
import { toast } from "../toast";
import { type CarryForwardOptions, VariantDialog } from "./VariantDialog";

const s = stylex.create({
  cardLink: {
    display: "block",
    textDecoration: "none",
    color: "inherit",
  },
  scenePreview: {
    paddingBlock: "6px",
    paddingInline: "8px",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-surface)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    display: "flex",
    flexDirection: "column",
    gap: 4,
  },
  footer: {
    borderTopWidth: 1,
    borderTopStyle: "solid",
    borderTopColor: "var(--color-border)",
    paddingTop: "var(--spacing-2)",
  },
});

const COLUMNS = { minWidth: 300 };

/** Projects gallery: displays all saved storyboards (projects) as cards; clicking one opens Step 1 (Idea view). */
export function StoryboardsLibrary({ onNewBlank }: { onNewBlank: () => void }) {
  const navigate = useNavigate();
  const query = useStoryboards();
  const createSb = useCreateStoryboard();
  const updateSb = useUpdateStoryboard();
  const deleteSb = useDeleteStoryboard();

  const [search, setSearch] = useState("");
  const [flowFilter, setFlowFilter] = useState<FlowId | "all">("all");
  const [copyTarget, setCopyTarget] = useState<SavedStoryboard | null>(null);
  const [renameTarget, setRenameTarget] = useState<SavedStoryboard | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<SavedStoryboard | null>(null);

  const list = query.data?.storyboards;
  const filtered = (list ?? []).filter((sb) => {
    if (flowFilter !== "all" && sb.flow !== flowFilter) return false;
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      sb.name.toLowerCase().includes(q) ||
      sb.variantLabel.toLowerCase().includes(q) ||
      sb.storyBrief.toLowerCase().includes(q)
    );
  });

  const handleCopy = async (data: { name: string; variantLabel: string; flow: FlowId; carryForward: CarryForwardOptions }) => {
    if (!copyTarget) return;
    const nextScript: DraftScript = {
      ...copyTarget.script,
      title: data.name,
      scenes: data.carryForward.visuals
        ? copyTarget.script.scenes
        : copyTarget.script.scenes.map((sc) => ({ ...sc, media_path: null })),
    };
    try {
      const res = await createSb.mutateAsync({
        name: data.name,
        flow: data.flow,
        speechMode: copyTarget.speechMode ?? undefined,
        parentId: copyTarget.parentId ?? copyTarget.id,
        sourceProject: `sb-${copyTarget.id.slice(0, 12)}`,
        variantLabel: data.variantLabel,
        storyBrief: copyTarget.storyBrief,
        language: copyTarget.language,
        scriptEngine: copyTarget.scriptEngine,
        scriptModel: copyTarget.scriptModel,
        carryForward: data.carryForward,
        script: nextScript,
      });
      setCopyTarget(null);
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
      navigate(studioPath("story", res.storyboard.id));
    } catch {}
  };

  const handleRename = async (data: { name: string; variantLabel: string }) => {
    if (!renameTarget) return;
    try {
      await updateSb.mutateAsync({
        id: renameTarget.id,
        payload: {
          name: data.name,
          variantLabel: data.variantLabel,
          script: { ...renameTarget.script, title: data.name },
        },
      });
      setRenameTarget(null);
      toast.ok("Project renamed");
    } catch {}
  };

  return (
    <VStack gap={4}>
      <HStack justify="between" align="center" wrap="wrap" gap={2}>
        <HStack gap={2} align="center">
          <Heading level={2}>Projects</Heading>
          {list && list.length > 0 && <Badge label={`${list.length}`} variant="neutral" />}
        </HStack>
        <HStack gap={2} align="center" wrap="wrap">
          <SegmentedControl label="Filter by flow" size="sm" value={flowFilter} onChange={(v) => setFlowFilter(v as FlowId | "all")}>
            <SegmentedControlItem value="all" label="All" />
            {FLOW_ORDER.map((id) => (
              <SegmentedControlItem key={id} value={id} label={FLOW_CONFIGS[id].label.replace(/^Path \d+ · /, "")} />
            ))}
          </SegmentedControl>
          {(list?.length ?? 0) > 3 && (
            <div style={{ minWidth: 220 }}>
              <TextInput label="Search projects" isLabelHidden value={search} onChange={setSearch} placeholder="Search projects…" />
            </div>
          )}
          <Button label="New Project" variant="primary" size="sm" icon={<Plus size={14} />} onClick={onNewBlank} />
        </HStack>
      </HStack>

      {!list ? (
        <Grid columns={COLUMNS} gap={4}>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} index={i} height={190} />
          ))}
        </Grid>
      ) : list.length === 0 ? (
        <EmptyState
          icon={<BookOpen size={32} />}
          title="No saved projects yet"
          description="Write a story idea in the Studio to save your first project—it will appear here ready to edit or copy."
          actions={<Button label="Create First Project" variant="primary" icon={<Plus size={14} />} onClick={onNewBlank} />}
        />
      ) : (
        <Grid columns={COLUMNS} gap={4}>
          {filtered.map((sb) => {
            const to = studioPath("story", sb.id);
            const previewScenes = sb.script.scenes.slice(0, 2);
            return (
              <Card key={sb.id} padding={3}>
                <VStack gap={3} height="100%" justify="between">
                  <Link to={to} {...stylex.props(s.cardLink)}>
                    <VStack gap={2}>
                      <HStack justify="between" align="start" gap={2}>
                        <Text weight="medium" maxLines={2}>
                          {sb.name}
                        </Text>
                        {sb.variantLabel && <Badge label={sb.variantLabel} variant="info" />}
                      </HStack>

                      <HStack gap={1} wrap="wrap" align="center">
                        <Badge
                          label={(FLOW_CONFIGS[sb.flow]?.label ?? sb.flow).replace(/^Path \d+ · /, "")}
                          variant="info"
                        />
                        <Badge label={`${sb.script.scenes.length} scenes`} variant="neutral" />
                        {sb.language && <Badge label={sb.language.toUpperCase()} variant="neutral" />}
                        <Text size="sm" type="supporting">
                          · <Timestamp value={Math.round(sb.updatedAt / 1000)} format="relative" />
                        </Text>
                      </HStack>

                      {sb.storyBrief && (
                        <Text size="sm" color="secondary" maxLines={2}>
                          {sb.storyBrief}
                        </Text>
                      )}

                      {previewScenes.length > 0 && (
                        <div {...stylex.props(s.scenePreview)}>
                          {previewScenes.map((sc) => (
                            <Text key={sc.index} size="sm" color="secondary" maxLines={1}>
                              {sc.index}. {sc.speaker ? `${sc.speaker}: ` : ""}
                              {sc.text}
                            </Text>
                          ))}
                        </div>
                      )}
                    </VStack>
                  </Link>

                  <div {...stylex.props(s.footer)}>
                    <HStack justify="between" align="center" gap={2}>
                      <Button label="Open Idea" size="sm" variant="primary" onClick={() => navigate(to)} />
                      <HStack gap={1}>
                        <Button
                          label="Copy"
                          size="sm"
                          variant="secondary"
                          icon={<CopyPlus size={13} />}
                          onClick={() => setCopyTarget(sb)}
                        />
                        <IconButton
                          label={`Rename ${sb.name}`}
                          tooltip="Rename"
                          size="sm"
                          variant="ghost"
                          icon={<Pencil size={14} />}
                          onClick={() => setRenameTarget(sb)}
                        />
                        <IconButton
                          label={`Delete ${sb.name}`}
                          tooltip="Delete project"
                          size="sm"
                          variant="ghost"
                          icon={<Trash2 size={14} />}
                          onClick={() => setDeleteTarget(sb)}
                        />
                      </HStack>
                    </HStack>
                  </div>
                </VStack>
              </Card>
            );
          })}
        </Grid>
      )}

      {copyTarget && (
        <VariantDialog
          mode="create"
          initialName={copyTarget.name}
          initialVariantLabel={copyTarget.variantLabel}
          initialFlow={copyTarget.flow}
          hasVisuals={true}
          hasAudio={true}
          busy={createSb.isPending}
          onClose={() => setCopyTarget(null)}
          onSubmit={handleCopy}
        />
      )}

      {renameTarget && (
        <VariantDialog
          mode="rename"
          initialName={renameTarget.name}
          initialVariantLabel={renameTarget.variantLabel}
          busy={updateSb.isPending}
          onClose={() => setRenameTarget(null)}
          onSubmit={handleRename}
        />
      )}

      <AlertDialog
        isOpen={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
        title={`Delete "${deleteTarget?.name ?? ""}"?`}
        description="This permanently deletes the saved project and its intermediate project files (voices and scene clips). Exported MP4 videos in your Library stay intact."
        cancelLabel="Cancel"
        actionLabel="Delete project"
        isActionLoading={deleteSb.isPending}
        onAction={async () => {
          if (!deleteTarget) return;
          await deleteSb.mutateAsync(deleteTarget.id);
          setDeleteTarget(null);
        }}
      />
    </VStack>
  );
}
