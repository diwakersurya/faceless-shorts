import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { Button } from "@astryxdesign/core/Button";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { HStack } from "@astryxdesign/core/HStack";
import { MetadataList, MetadataListItem } from "@astryxdesign/core/MetadataList";
import { Text } from "@astryxdesign/core/Text";
import { Timestamp } from "@astryxdesign/core/Timestamp";
import { Token } from "@astryxdesign/core/Token";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Copy, Download, FileEdit, FileX, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { type SavedProject, type Video, api } from "../api";
import { copyText } from "../clipboard";
import { useDeleteVideo } from "../queries";
import { exportPath } from "../route";
import { toast } from "../toast";
import { megabytes } from "./Library";

const NARROW = "@media (max-width: 760px)";

const s = stylex.create({
  body: { display: "grid", gridTemplateColumns: { default: "minmax(0, 300px) minmax(0, 1fr)", [NARROW]: "minmax(0, 1fr)" }, gap: "var(--spacing-5)", padding: "var(--spacing-4)" },
  player: {
    width: { default: "100%", [NARROW]: "auto" },
    maxHeight: { default: "none", [NARROW]: "60dvh" },
    justifySelf: "center",
    aspectRatio: "9 / 16",
    borderRadius: "var(--radius-element)",
    backgroundColor: "#000",
  },
});

function Details({ video, onClose, onEditProject }: { video: Video; onClose: () => void; onEditProject?: (project: SavedProject) => void }) {
  const remove = useDeleteVideo();
  const [confirming, setConfirming] = useState(false);
  const [loadingProject, setLoadingProject] = useState(false);
  const hashtags = video.tags.map((t) => "#" + t).join(" ");

  const openEditor = async () => {
    setLoadingProject(true);
    try {
      const project = await api.videoProject(video.name);
      onClose();
      onEditProject?.(project);
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : "Could not load project.");
    } finally {
      setLoadingProject(false);
    }
  };

  return (
    <div {...stylex.props(s.body)}>
      <video {...stylex.props(s.player)} src={api.videoUrl(video.name)} poster={api.posterUrl(video.name)} controls autoPlay playsInline />
      <VStack gap={4}>
        {video.caption && (
          <VStack gap={2}>
            <Text type="label">Caption</Text>
            <Text>{video.caption}</Text>
          </VStack>
        )}
        {video.tags.length > 0 && (
          <VStack gap={2}>
            <Text type="label">Tags</Text>
            <HStack gap={1} wrap="wrap">
              {video.tags.map((t) => (
                <Token key={t} label={"#" + t} size="sm" />
              ))}
            </HStack>
          </VStack>
        )}
        <HStack gap={2} wrap="wrap">
          {video.title && <Button label="Copy title" size="sm" icon={<Copy size={14} />} onClick={() => copyText(video.title!, "Title copied")} />}
          {video.caption && <Button label="Copy caption" size="sm" icon={<Copy size={14} />} onClick={() => copyText(video.caption!, "Caption copied")} />}
          {hashtags && <Button label="Copy tags" size="sm" icon={<Copy size={14} />} onClick={() => copyText(hashtags, "Tags copied")} />}
          {video.config && (
            <Button
              label="Copy config"
              size="sm"
              icon={<Copy size={14} />}
              onClick={() => copyText(JSON.stringify(video.config, null, 2), "Render config copied")}
            />
          )}
        </HStack>
        {video.config && (
          <VStack gap={2}>
            <Text type="label">Render configuration</Text>
            <HStack gap={1} wrap="wrap">
              {video.config.videoEngine && (
                <Token
                  label={`Video: ${video.config.videoEngine === "none" ? `still (${video.config.imageEngine ?? "image"})` : video.config.videoEngine}`}
                  size="sm"
                />
              )}
              {video.config.useVideoAudio ? (
                <Token label="Audio: built-in video audio" size="sm" />
              ) : (
                video.config.ttsEngine && (
                  <Token label={`Audio: ${video.config.ttsEngine}${video.config.voice ? ` (${video.config.voice})` : ""}`} size="sm" />
                )
              )}
              {video.config.language && <Token label={`Lang: ${video.config.language}`} size="sm" />}
              {video.config.speechMode && <Token label={`Mode: ${video.config.speechMode}`} size="sm" />}
              {video.config.quality && <Token label={`Quality: ${video.config.quality}`} size="sm" />}
              {video.config.artStyle && <Token label={`Style: ${video.config.artStyle}`} size="sm" />}
              {video.config.transition && <Token label={`Transition: ${video.config.transition}`} size="sm" />}
              {video.config.subtitlesEnabled !== undefined && (
                <Token
                  label={
                    video.config.subtitlesEnabled
                      ? `Subtitles: ${video.config.subtitleStyle ?? "on"}`
                      : "Subtitles: off"
                  }
                  size="sm"
                />
              )}
              {video.config.music && video.config.music !== "none" && <Token label={`Music: ${video.config.music}`} size="sm" />}
              {video.config.effects && video.config.effects !== "none" && <Token label={`FX: ${video.config.effects}`} size="sm" />}
              {video.config.featuring && video.config.featuring.length > 0 && (
                <Token label={`Cast: ${video.config.featuring.join(", ")}`} size="sm" />
              )}
              {video.config.sceneCount && <Token label={`Scenes: ${video.config.sceneCount}`} size="sm" />}
            </HStack>
          </VStack>
        )}
        <MetadataList>
          <MetadataListItem label="Made">
            <Timestamp value={video.createdAt} format="date_time" />
          </MetadataListItem>
          <MetadataListItem label="Size">{megabytes(video.size)}</MetadataListItem>
          <MetadataListItem label="File">{video.name}</MetadataListItem>
        </MetadataList>
        <HStack gap={2} justify="between" wrap="wrap">
          <HStack gap={2}>
            <Button label="Download" variant="primary" icon={<Download size={16} />} href={api.downloadUrl(video.name)} />
            {video.hasProject && onEditProject && (
              <Button label="Edit & Re-render" variant="secondary" icon={<FileEdit size={16} />} isLoading={loadingProject} onClick={openEditor} />
            )}
          </HStack>
          <Button label="Delete" variant="destructive" icon={<Trash2 size={16} />} onClick={() => setConfirming(true)} />
        </HStack>
      </VStack>
      <AlertDialog
        isOpen={confirming}
        onOpenChange={setConfirming}
        title="Delete this short?"
        description="The video file and its title, caption and tags are removed from the output folder. This cannot be undone."
        actionLabel="Delete short"
        isActionLoading={remove.isPending}
        onAction={() => remove.mutate(video.name, { onSettled: () => setConfirming(false) })}
      />
    </div>
  );
}

/** One short, opened from the list or from a link. `videos` undefined = the list is still loading. */
export function VideoDialog({ name, videos, onEditProject }: { name: string; videos: Video[] | undefined; onEditProject?: (project: SavedProject) => void }) {
  const navigate = useNavigate();
  const close = () => navigate(exportPath());
  const onOpenChange = (open: boolean) => {
    if (!open) close();
  };
  const video = videos?.find((v) => v.name === name);
  return (
    <Dialog isOpen onOpenChange={onOpenChange} purpose="info" width={820} maxHeight="90dvh">
      <DialogHeader title={video?.title ?? name} onOpenChange={onOpenChange} />
      {video ? (
        <Details key={video.name} video={video} onClose={close} onEditProject={onEditProject} />
      ) : videos ? (
        <EmptyState icon={<FileX size={32} />} title="This short is no longer there" description="It may have been deleted." actions={<Button label="Back to your shorts" onClick={close} />} />
      ) : null}
    </Dialog>
  );
}
