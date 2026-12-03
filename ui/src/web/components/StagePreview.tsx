import { Badge } from "@astryxdesign/core/Badge";
import { Card } from "@astryxdesign/core/Card";
import { HStack } from "@astryxdesign/core/HStack";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { ChevronLeft, ChevronRight, Clapperboard, Mic } from "lucide-react";
import type { RenderRequest, SceneDraft } from "../../shared/schema";
import type { Options } from "../api";
import { StylePreview } from "./StylePreview";

const s = stylex.create({
  stageWrap: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    gap: "var(--spacing-3)",
    backgroundImage: "var(--studio-stage-glow)",
    borderRadius: "var(--radius-element)",
    paddingBlock: "var(--spacing-1)",
  },
  bezel: {
    position: "relative",
    width: "100%",
    maxWidth: 276,
    padding: 8,
    borderRadius: 32,
    backgroundColor: "#141414",
    boxShadow: "0 18px 36px rgba(0, 0, 0, 0.28), 0 4px 12px rgba(0, 0, 0, 0.16), inset 0 0 0 1px rgba(255, 255, 255, 0.1)",
  },
  notch: {
    position: "absolute",
    top: 14,
    left: "50%",
    transform: "translateX(-50%)",
    width: 64,
    height: 12,
    borderRadius: 99,
    backgroundColor: "rgba(0, 0, 0, 0.55)",
    zIndex: 4,
    pointerEvents: "none",
  },
  phone: {
    position: "relative",
    width: "100%",
    aspectRatio: "9 / 16",
    borderRadius: 24,
    overflow: "hidden",
    background: "radial-gradient(circle at 30% 20%, #242424 0%, #141414 60%, #0b0b0b 100%)",
    display: "flex",
    flexDirection: "column",
    justifyContent: "space-between",
    padding: "28px 14px 14px",
    color: "#fff",
    boxSizing: "border-box",
  },
  stickPaper: {
    background: "#faf7f0",
    color: "#1c1c20",
  },
  watermark: {
    fontSize: 11,
    opacity: 0.72,
    textAlign: "center",
    letterSpacing: "0.03em",
  },
  hookBanner: {
    alignSelf: "center",
    backgroundColor: "rgba(0,0,0,0.68)",
    color: "#fff",
    padding: "4px 10px",
    borderRadius: 6,
    fontWeight: 800,
    fontSize: 12,
    textAlign: "center",
    maxWidth: "92%",
  },
  stickHeadline: {
    alignSelf: "center",
    color: "#1c1c20",
    fontWeight: 900,
    fontSize: 14,
    textAlign: "center",
    letterSpacing: "0.02em",
    textTransform: "uppercase",
  },
  slate: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
    textAlign: "center",
    padding: "16px 12px",
    borderRadius: 14,
    backgroundColor: "rgba(255, 255, 255, 0.06)",
    backdropFilter: "blur(8px)",
  },
  stickSlate: {
    backgroundColor: "rgba(28, 28, 32, 0.05)",
  },
  speakerPill: {
    display: "inline-flex",
    alignItems: "center",
    gap: 5,
    fontSize: 11,
    fontWeight: 600,
    padding: "3px 10px",
    borderRadius: 99,
    backgroundColor: "rgba(244, 63, 94, 0.24)",
    color: "#ffe4e6",
    border: "1px solid rgba(251, 113, 133, 0.35)",
  },
  stickSpeakerPill: {
    backgroundColor: "var(--studio-crimson-soft)",
    color: "var(--studio-crimson)",
    border: "1px solid var(--studio-crimson-border)",
  },
  spokenBox: {
    fontSize: 13,
    fontWeight: 500,
    lineHeight: 1.4,
    maxHeight: 84,
    overflow: "hidden",
  },
  promptText: {
    fontSize: 11,
    opacity: 0.68,
    lineHeight: 1.35,
    maxHeight: 52,
    overflow: "hidden",
  },
  progressTrack: {
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
    height: 3,
    backgroundColor: "rgba(255,255,255,0.16)",
    zIndex: 3,
  },
  progressFill: {
    height: "100%",
    backgroundColor: "#f5c542",
    transition: "width 180ms ease",
  },
  mediaBg: {
    position: "absolute",
    inset: 0,
    width: "100%",
    height: "100%",
    objectFit: "cover",
    zIndex: 0,
  },
  overlayLayer: {
    position: "relative",
    zIndex: 2,
    display: "flex",
    flexDirection: "column",
    justifyContent: "space-between",
    height: "100%",
    pointerEvents: "none",
  },
  videoControlsWrap: {
    position: "absolute",
    inset: 0,
    zIndex: 0,
  },
  transport: {
    width: "100%",
    maxWidth: 276,
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    padding: "4px 6px",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-surface)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
  },
});

export function estimateSceneSeconds(text: string): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(2.0, Math.round((words / 2.6) * 10) / 10);
}

type Props = {
  options: Options;
  form: RenderRequest;
  scene: SceneDraft | undefined;
  sceneIndex: number;
  totalScenes: number;
  sceneAsset?: { imageUrl: string | null; clipUrl: string | null } | null;
  realDurationSec?: number | null;
  onSelectScene: (idx: number) => void;
};

/** 9:16 mobile reel monitor for the selected scene. */
export function StagePreview({ options, form, scene, sceneIndex, totalScenes, sceneAsset, realDurationSec, onSelectScene }: Props) {
  const effectiveEngine = scene?.video_engine || form.videoEngine;
  const isStickman = effectiveEngine === "stickman";
  const selectedSubStyle = options.subtitleStyles.find((st) => st.value === form.subtitleStyle);
  const progressPct = totalScenes > 0 ? Math.round(((sceneIndex + 1) / totalScenes) * 100) : 0;
  const duration = realDurationSec && realDurationSec > 0 ? realDurationSec : scene ? estimateSceneSeconds(scene.text) : 0;
  const hasRealMedia = Boolean(sceneAsset?.clipUrl || sceneAsset?.imageUrl);

  return (
    <Card padding={4}>
      <div {...stylex.props(s.stageWrap)}>
        <HStack justify="between" align="center" width="100%">
          <HStack gap={1.5} align="center">
            <Clapperboard size={15} />
            <Text size="sm" weight="medium">
              Preview
            </Text>
          </HStack>
          <Badge
            label={sceneAsset?.clipUrl ? "Video ready" : sceneAsset?.imageUrl ? "Visual ready" : `Scene ${sceneIndex + 1} of ${totalScenes}`}
            variant={hasRealMedia ? "success" : "neutral"}
          />
        </HStack>

        <div {...stylex.props(s.bezel)}>
          <div {...stylex.props(s.notch)} />
          <div {...stylex.props(s.phone, !hasRealMedia && isStickman && s.stickPaper)}>
            {sceneAsset?.clipUrl ? (
              <div {...stylex.props(s.videoControlsWrap)}>
                <video
                  key={sceneAsset.clipUrl}
                  {...stylex.props(s.mediaBg)}
                  src={sceneAsset.clipUrl}
                  autoPlay
                  loop
                  muted
                  playsInline
                  controls
                />
              </div>
            ) : sceneAsset?.imageUrl ? (
              <img key={sceneAsset.imageUrl} {...stylex.props(s.mediaBg)} src={sceneAsset.imageUrl} alt={`Scene ${sceneIndex + 1}`} />
            ) : null}

            <div {...stylex.props(s.overlayLayer)}>
              <VStack gap={1}>
                {form.watermark && <div {...stylex.props(s.watermark)}>{form.watermark}</div>}
                {sceneIndex === 0 && form.hookTitle && <div {...stylex.props(s.hookBanner)}>{form.hookTitle}</div>}
                {!hasRealMedia && isStickman && scene?.stick?.headline && <div {...stylex.props(s.stickHeadline)}>{scene.stick.headline}</div>}
              </VStack>

              {!hasRealMedia && (
                <div {...stylex.props(s.slate, isStickman && s.stickSlate)}>
                  <span {...stylex.props(s.speakerPill, isStickman && s.stickSpeakerPill)}>
                    <Mic size={11} />
                    {scene?.speaker || "Narrator"}
                  </span>
                  <div {...stylex.props(s.spokenBox)}>
                    {scene?.text?.trim() ? `“${scene.text.trim()}”` : "Add dialogue for this scene…"}
                  </div>
                  {scene?.visual_prompt?.trim() && (
                    <div {...stylex.props(s.promptText)}>{scene.visual_prompt.trim()}</div>
                  )}
                </div>
              )}

              <VStack gap={1}>
                {form.subtitlesEnabled && (
                  <StylePreview
                    styleChoice={selectedSubStyle}
                    enabled={true}
                    position={form.subtitlePosition || "auto"}
                    wordsPerScreen={form.wordsPerScreen ?? null}
                  />
                )}
              </VStack>
            </div>

            {form.progressBar && (
              <div {...stylex.props(s.progressTrack)}>
                <div {...stylex.props(s.progressFill)} style={{ width: `${progressPct}%` }} />
              </div>
            )}
          </div>
        </div>

        <div {...stylex.props(s.transport)}>
          <IconButton
            label="Previous scene"
            size="sm"
            variant="ghost"
            icon={<ChevronLeft size={16} />}
            isDisabled={sceneIndex <= 0}
            onClick={() => onSelectScene(sceneIndex - 1)}
          />
          <Text size="sm" weight="medium">
            Scene {sceneIndex + 1} / {totalScenes} · {realDurationSec ? `${duration.toFixed(1)}s` : `~${duration.toFixed(1)}s`}
          </Text>
          <IconButton
            label="Next scene"
            size="sm"
            variant="ghost"
            icon={<ChevronRight size={16} />}
            isDisabled={sceneIndex >= totalScenes - 1}
            onClick={() => onSelectScene(sceneIndex + 1)}
          />
        </div>
      </div>
    </Card>
  );
}
