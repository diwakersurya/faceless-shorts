import { AspectRatio } from "@astryxdesign/core/AspectRatio";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { ClickableCard } from "@astryxdesign/core/ClickableCard";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { Grid } from "@astryxdesign/core/Grid";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { Timestamp } from "@astryxdesign/core/Timestamp";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Film, Play, Plus } from "lucide-react";
import { type Video, api } from "../api";
import { format } from "../route";

const s = stylex.create({
  posterWrap: {
    position: "relative",
    width: "100%",
    height: "100%",
    borderRadius: "var(--radius-element)",
    overflow: "hidden",
    backgroundColor: "#0e0e12",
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
    width: 32,
    height: 32,
    borderRadius: "50%",
    backgroundColor: "rgba(0,0,0,0.68)",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    backdropFilter: "blur(6px)",
  },
});

export const megabytes = (bytes: number) => `${(bytes / 1e6).toFixed(1)} MB`;
const COLUMNS = { minWidth: 190 };

function VideoCard({ video }: { video: Video }) {
  const title = video.title ?? video.name;
  return (
    <ClickableCard label={`Open ${title}`} href={format({ video: video.name })} padding={2}>
      <VStack gap={2}>
        <AspectRatio ratio={9 / 16}>
          <div {...stylex.props(s.posterWrap)}>
            <img {...stylex.props(s.frame)} src={api.posterUrl(video.name)} alt="" loading="lazy" />
            <div {...stylex.props(s.playPill)}>
              <Play size={14} fill="currentColor" />
            </div>
          </div>
        </AspectRatio>
        <VStack gap={0}>
          <Text weight="medium" maxLines={2}>
            {title}
          </Text>
          <Text size="sm" type="supporting">
            <Timestamp value={video.createdAt} format="relative" /> · {megabytes(video.size)}
          </Text>
        </VStack>
      </VStack>
    </ClickableCard>
  );
}

/** Exported reels gallery, newest first. */
export function Library({ videos, onNewReel }: { videos: Video[] | undefined; onNewReel?: () => void }) {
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
            <VideoCard key={v.name} video={v} />
          ))}
        </Grid>
      )}
    </VStack>
  );
}
