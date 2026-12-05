import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { HStack } from "@astryxdesign/core/HStack";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { ArrowLeft, ArrowRight, Copy, Film, Mic, Plus, RefreshCw, Trash2 } from "lucide-react";
import type { RenderRequest, SceneDraft } from "../../shared/schema";
import type { ProjectAssets } from "../api";
import { estimateSceneSeconds } from "./StagePreview";

const s = stylex.create({
  rail: {
    display: "flex",
    alignItems: "stretch",
    gap: "var(--spacing-2)",
    overflowX: "auto",
    paddingBlock: "var(--spacing-1)",
  },
  clip: {
    position: "relative",
    minWidth: 176,
    maxWidth: 250,
    flexShrink: 0,
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-card, #ffffff)",
    overflow: "hidden",
    cursor: "pointer",
    display: "flex",
    flexDirection: "column",
    textAlign: "left",
    transition: "border-color 140ms ease, box-shadow 140ms ease",
  },
  clipSelected: {
    borderColor: "var(--studio-accent)",
    boxShadow: "0 0 0 2px var(--studio-accent-soft)",
  },
  thumbWrap: {
    position: "relative",
    width: "100%",
    height: 76,
    backgroundColor: "#141414",
    overflow: "hidden",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
  },
  thumb: {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    display: "block",
  },
  thumbPlaceholder: {
    width: "100%",
    height: "100%",
    background: "linear-gradient(135deg, #1a1a1a 0%, #262626 100%)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    color: "rgba(255,255,255,0.45)",
    fontSize: 11,
    fontWeight: 600,
    letterSpacing: "0.04em",
  },
  thumbOverlay: {
    position: "absolute",
    top: 6,
    left: 6,
    right: 6,
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    pointerEvents: "none",
  },
  timeChip: {
    fontSize: 11,
    fontWeight: 600,
    color: "#fff",
    backgroundColor: "rgba(0,0,0,0.68)",
    padding: "2px 6px",
    borderRadius: 6,
    backdropFilter: "blur(4px)",
  },
  readyDot: {
    width: 8,
    height: 8,
    borderRadius: "50%",
    backgroundColor: "var(--studio-emerald, #10b981)",
    boxShadow: "0 0 0 2px rgba(0,0,0,0.45)",
  },
  clipBody: {
    padding: "var(--spacing-2)",
    display: "flex",
    flexDirection: "column",
    gap: 6,
    flex: 1,
    justifyContent: "space-between",
  },
  snippet: {
    fontSize: 12,
    lineHeight: 1.35,
    overflow: "hidden",
    display: "-webkit-box",
    WebkitLineClamp: 2,
    WebkitBoxOrient: "vertical",
  },
  connector: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    paddingInline: 1,
  },
  connectorDot: {
    width: 6,
    height: 6,
    borderRadius: "50%",
    backgroundColor: "var(--color-border)",
  },
  addTile: {
    minWidth: 108,
    flexShrink: 0,
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "dashed",
    borderColor: "var(--color-border)",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    cursor: "pointer",
    backgroundColor: "var(--color-background-surface)",
    color: "var(--color-text-secondary)",
    padding: "var(--spacing-3)",
  },
  audioTrack: {
    display: "flex",
    flexWrap: "wrap",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "var(--spacing-3)",
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--studio-cyan-soft)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--studio-cyan-border)",
    cursor: "pointer",
  },
  timecode: {
    fontFamily: "var(--font-family-code)",
    fontSize: "var(--font-size-xs)",
    color: "var(--color-text-secondary)",
  },
});

const SCENE_GRADIENTS = [
  "linear-gradient(135deg, #b91c1c 0%, #f97316 100%)",
  "linear-gradient(135deg, #0369a1 0%, #06b6d4 100%)",
  "linear-gradient(135deg, #047857 0%, #10b981 100%)",
  "linear-gradient(135deg, #b45309 0%, #f59e0b 100%)",
  "linear-gradient(135deg, #be123c 0%, #fb7185 100%)",
];

const fmtTimecode = (sec: number) => {
  const m = Math.floor(sec / 60);
  const s_ = (sec % 60).toFixed(1).padStart(4, "0");
  return `${String(m).padStart(2, "0")}:${s_}`;
};

type Props = {
  scenes: SceneDraft[];
  selectedIndex: number;
  form: RenderRequest;
  assets?: ProjectAssets;
  hasSavedProject: boolean;
  regenerateScenes: number[];
  onSelect: (index: number) => void;
  onMove: (index: number, dir: -1 | 1) => void;
  onDuplicate: (index: number) => void;
  onRemove: (index: number) => void;
  onAdd: () => void;
  onOpenReelSettings: () => void;
  onRegenerateScene?: (index: number) => void;
  busy?: boolean;
};

/** Studio filmstrip timeline with scene cards and dedicated audio track bar. */
export function TimelineStrip({
  scenes,
  selectedIndex,
  form,
  assets,
  hasSavedProject,
  regenerateScenes,
  onSelect,
  onMove,
  onDuplicate,
  onRemove,
  onAdd,
  onOpenReelSettings,
  onRegenerateScene,
  busy = false,
}: Props) {
  const realDurs = assets?.voice?.sceneDurations ?? [];
  const totalSec = assets?.voice?.durationSec ?? scenes.reduce((acc, sc) => acc + estimateSceneSeconds(sc.text), 0);

  return (
    <Card padding={3}>
      <VStack gap={3}>
        <HStack justify="between" align="center" wrap="wrap" gap={2}>
          <HStack gap={2} align="center">
            <Text size="sm" weight="medium">
              Timeline
            </Text>
            <span {...stylex.props(s.timecode)}>
              {assets?.voice ? "" : "~"}
              {fmtTimecode(totalSec)}
            </span>
            <Badge label={`${scenes.length} ${scenes.length === 1 ? "scene" : "scenes"}`} variant="neutral" />
          </HStack>
          <Button label="Add scene" size="sm" variant="secondary" icon={<Plus size={14} />} onClick={onAdd} />
        </HStack>

        <div {...stylex.props(s.rail)}>
          {scenes.map((scene, idx) => {
            const sceneNum = idx + 1;
            const dur = realDurs[idx] && realDurs[idx]! > 0 ? realDurs[idx]! : estimateSceneSeconds(scene.text);
            const selected = idx === selectedIndex;
            const asset = assets?.scenes.find((a) => a.index === sceneNum);
            const hasMedia = Boolean(asset?.clipUrl || asset?.imageUrl || scene.media_path);
            const markedRegen = hasSavedProject && regenerateScenes.includes(sceneNum);
            const widthPx = Math.min(250, Math.max(176, Math.round(dur * 34)));

            return (
              <div key={idx} style={{ display: "flex", alignItems: "stretch", gap: 6 }}>
                <div
                  role="button"
                  tabIndex={0}
                  {...stylex.props(s.clip, selected && s.clipSelected)}
                  style={{ width: widthPx }}
                  onClick={() => onSelect(idx)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") onSelect(idx);
                  }}
                >
                  <div {...stylex.props(s.thumbWrap)}>
                    {asset?.imageUrl ? (
                      <img {...stylex.props(s.thumb)} src={asset.imageUrl} alt={`Scene ${sceneNum}`} />
                    ) : (
                      <div
                        {...stylex.props(s.thumbPlaceholder)}
                        style={{ background: SCENE_GRADIENTS[idx % SCENE_GRADIENTS.length], color: "rgba(255,255,255,0.88)" }}
                      >
                        SCENE {String(sceneNum).padStart(2, "0")}
                      </div>
                    )}
                    <div {...stylex.props(s.thumbOverlay)}>
                      <span {...stylex.props(s.timeChip)}>
                        {String(sceneNum).padStart(2, "0")} · {dur.toFixed(1)}s
                      </span>
                      {hasMedia && <span {...stylex.props(s.readyDot)} title="Visual ready" />}
                    </div>
                  </div>

                  <div {...stylex.props(s.clipBody)}>
                    <div {...stylex.props(s.snippet)}>
                      {scene.text.trim() || <span style={{ opacity: 0.5 }}>Empty dialogue…</span>}
                    </div>

                    <HStack justify="between" align="center" gap={1}>
                      <HStack gap={1} align="center">
                        <Badge label={scene.speaker || "Narrator"} variant={selected ? "info" : "neutral"} />
                        {markedRegen && <Badge label="Updating" variant="warning" />}
                      </HStack>

                      <HStack gap={0.5}>
                        {onRegenerateScene && form.videoEngine !== "manual" && (
                          <IconButton
                            label={hasMedia ? `Regenerate Scene ${idx + 1}` : `Generate Scene ${idx + 1}`}
                            tooltip={hasMedia ? "Regenerate this scene clip" : "Generate this scene clip"}
                            icon={<RefreshCw size={12} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={busy}
                            onClick={(e) => {
                              e.stopPropagation();
                              onRegenerateScene(idx);
                            }}
                          />
                        )}
                        {selected && (
                          <>
                            <IconButton
                              label="Move left"
                              icon={<ArrowLeft size={12} />}
                              size="sm"
                              variant="ghost"
                              isDisabled={idx === 0}
                              onClick={(e) => {
                                e.stopPropagation();
                                onMove(idx, -1);
                              }}
                            />
                            <IconButton
                              label="Move right"
                              icon={<ArrowRight size={12} />}
                              size="sm"
                              variant="ghost"
                              isDisabled={idx === scenes.length - 1}
                              onClick={(e) => {
                                e.stopPropagation();
                                onMove(idx, 1);
                              }}
                            />
                            <IconButton
                              label="Duplicate scene"
                              icon={<Copy size={12} />}
                              size="sm"
                              variant="ghost"
                              onClick={(e) => {
                                e.stopPropagation();
                                onDuplicate(idx);
                              }}
                            />
                          </>
                        )}
                        <IconButton
                          label="Remove scene"
                          tooltip="Remove scene from timeline"
                          icon={<Trash2 size={12} />}
                          size="sm"
                          variant="ghost"
                          isDisabled={scenes.length <= 1}
                          onClick={(e) => {
                            e.stopPropagation();
                            onRemove(idx);
                          }}
                        />
                      </HStack>
                    </HStack>
                  </div>
                </div>

                {idx < scenes.length - 1 && (
                  <div {...stylex.props(s.connector)} title={`Transition: ${form.transition}`}>
                    <div {...stylex.props(s.connectorDot)} />
                  </div>
                )}
              </div>
            );
          })}

          <button type="button" {...stylex.props(s.addTile)} onClick={onAdd}>
            <Plus size={18} />
            <Text size="sm">Add scene</Text>
          </button>
        </div>

        {/* Dedicated Audio & Export Summary Lane */}
        <div
          role="button"
          tabIndex={0}
          {...stylex.props(s.audioTrack)}
          onClick={onOpenReelSettings}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") onOpenReelSettings();
          }}
        >
          <HStack gap={2} align="center">
            <Mic size={14} />
            <Text size="sm" weight="medium">
              {assets?.voice ? `Voice track · ${assets.voice.durationSec.toFixed(1)}s` : "Voice track not generated yet"}
            </Text>
            {assets?.voice?.url && (
              <audio
                key={assets.voice.url}
                src={assets.voice.url}
                controls
                style={{ height: 28, maxWidth: 240 }}
                onClick={(e) => e.stopPropagation()}
              />
            )}
          </HStack>
          <HStack gap={2} align="center">
            <Film size={14} />
            <Text size="sm" type="supporting">
              Subtitles: {form.subtitlesEnabled ? form.subtitleStyle : "Off"} · {form.quality}
            </Text>
          </HStack>
        </div>
      </VStack>
    </Card>
  );
}
