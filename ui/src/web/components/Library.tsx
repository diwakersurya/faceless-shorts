import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { AspectRatio } from "@astryxdesign/core/AspectRatio";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { Timestamp } from "@astryxdesign/core/Timestamp";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Film, Play, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { type Video, api } from "../api";
import { useDeleteVideo } from "../queries";
import { exportPath } from "../route";

const s = stylex.create({
  cardLink: {
    display: "block",
    textDecoration: "none",
    color: "inherit",
  },
  posterWrap: {
    position: "relative",
    width: "100%",
    height: "100%",
    borderRadius: "var(--radius-element)",
    overflow: "hidden",
    backgroundColor: "#121212",
  },
  frame: {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    display: "block",
  },
  playPill: {
    position: "absolute",
    right: 10,
    bottom: 10,
    width: 34,
    height: 34,
    borderRadius: "50%",
    backgroundColor: "var(--studio-accent)",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    boxShadow: "0 4px 14px var(--studio-accent-glow)",
  },
});

export const megabytes = (bytes: number) => `${(bytes / 1e6).toFixed(1)} MB`;
const COLUMNS = { minWidth: 190 };

function VideoCard({ video, onDelete }: { video: Video; onDelete: (video: Video) => void }) {
  const title = video.title ?? video.name;
  const to = exportPath(video.name);
  const cfg = video.config;
  const engineLabel = cfg?.videoEngine && cfg.videoEngine !== "none" ? cfg.videoEngine : cfg?.imageEngine;
  return (
    <Card padding={2}>
      <VStack gap={2}>
        <Link to={to} aria-label={`Open ${title}`} {...stylex.props(s.cardLink)}>
          <AspectRatio ratio={9 / 16}>
            <div {...stylex.props(s.posterWrap)}>
              <img {...stylex.props(s.frame)} src={api.posterUrl(video.name)} alt="" loading="lazy" />
              <div {...stylex.props(s.playPill)}>
                <Play size={14} fill="currentColor" />
              </div>
            </div>
          </AspectRatio>
        </Link>
        <HStack justify="between" align="start" gap={1}>
          <Link to={to} {...stylex.props(s.cardLink)} style={{ minWidth: 0, flex: 1 }}>
            <VStack gap={1}>
              <Text weight="medium" maxLines={2}>
                {title}
              </Text>
              <Text size="sm" type="supporting">
                <Timestamp value={video.createdAt} format="relative" /> · {megabytes(video.size)}
              </Text>
              {cfg && (
                <HStack gap={1} wrap="wrap">
                  {engineLabel && <Badge label={engineLabel} variant="info" />}
                  {cfg.language && <Badge label={cfg.language.toUpperCase()} variant="neutral" />}
                  {cfg.quality && <Badge label={cfg.quality} variant="neutral" />}
                  {cfg.useVideoAudio && <Badge label="video audio" variant="success" />}
                </HStack>
              )}
            </VStack>
          </Link>
          <IconButton
            label={`Delete ${title}`}
            tooltip="Delete reel"
            size="sm"
            variant="ghost"
            icon={<Trash2 size={14} />}
            onClick={() => onDelete(video)}
          />
        </HStack>
      </VStack>
    </Card>
  );
}

/** Exported reels gallery, newest first. */
export function Library({ videos, onNewReel }: { videos: Video[] | undefined; onNewReel?: () => void }) {
  const remove = useDeleteVideo();
  const [pendingDelete, setPendingDelete] = useState<Video | null>(null);

  return (
    <VStack gap={4}>
      <HStack justify="between" align="center" wrap="wrap" gap={2}>
        <HStack gap={2} align="center">
          <Heading level={2}>Exported Reels</Heading>
          {videos && videos.length > 0 && <Badge label={`${videos.length}`} variant="neutral" />}
        </HStack>
        {onNewReel && <Button label="Back to Studio" variant="primary" size="sm" icon={<Plus size={14} />} onClick={onNewReel} />}
      </HStack>
      {!videos ? (
        <Grid columns={COLUMNS} gap={4}>
          {[0, 1, 2, 3].map((i) => (
            <AspectRatio key={i} ratio={9 / 19}>
              <Skeleton index={i} />
            </AspectRatio>
          ))}
        </Grid>
      ) : videos.length === 0 ? (
        <EmptyState
          icon={<Film size={32} />}
          title="No exported reels yet"
          description="Create your first reel in the Studio — finished exports appear here ready to watch, download, or remix."
        />
      ) : (
        <Grid columns={COLUMNS} gap={4}>
          {videos.map((v) => (
            <VideoCard key={v.name} video={v} onDelete={setPendingDelete} />
          ))}
        </Grid>
      )}

      <AlertDialog
        isOpen={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open) setPendingDelete(null);
        }}
        title={`Delete "${pendingDelete?.title ?? pendingDelete?.name ?? "this reel"}"?`}
        description="The video file and its title, caption, and tags will be permanently removed from the output folder. This cannot be undone."
        cancelLabel="Cancel"
        actionLabel="Delete reel"
        isActionLoading={remove.isPending}
        onAction={() => {
          if (!pendingDelete) return;
          remove.mutate(pendingDelete.name, { onSettled: () => setPendingDelete(null) });
        }}
      />
    </VStack>
  );
}
