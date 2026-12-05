import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export type RemotionWord = {
  word: string;
  startSec: number;
  endSec: number;
};

export type RemotionScene = {
  index: number;
  startSec: number;
  endSec: number;
  durationSec: number;
  imagePath: string;
  motion: string;
  text: string;
  speaker?: string;
  words: RemotionWord[];
};

export type FacelessReelProps = {
  title: string;
  audioPath: string;
  subtitleStyle?: string;
  scenes: RemotionScene[];
};

const KenBurnsImage: React.FC<{ src: string; motion: string; durationFrames: number }> = ({
  src,
  motion,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const progress = Math.min(1, Math.max(0, frame / Math.max(1, durationFrames - 1)));

  let scale = interpolate(progress, [0, 1], [1.0, 1.12]);
  let tx = 0;
  let ty = 0;

  if (motion === "dramatic_zoom_out") {
    scale = interpolate(progress, [0, 1], [1.16, 1.0]);
  } else if (motion === "pan_left") {
    scale = 1.14;
    tx = interpolate(progress, [0, 1], [40, -40]);
  } else if (motion === "pan_right") {
    scale = 1.14;
    tx = interpolate(progress, [0, 1], [-40, 40]);
  } else if (motion === "rise_up") {
    scale = 1.12;
    ty = interpolate(progress, [0, 1], [35, -35]);
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#0b0d12" }}>
      <Img
        src={src}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
        }}
      />
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.22) 0%, rgba(0,0,0,0.0) 35%, rgba(0,0,0,0.58) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

const KaraokeCaption: React.FC<{ words: RemotionWord[]; fps: number }> = ({ words, fps }) => {
  const frame = useCurrentFrame();
  const t = frame / fps;
  const activeIdx = words.findIndex((w) => t >= w.startSec && t <= w.endSec);
  if (activeIdx < 0) return null;

  const pageStart = Math.floor(activeIdx / 4) * 4;
  const chunk = words.slice(pageStart, pageStart + 4);

  return (
    <div
      style={{
        position: "absolute",
        bottom: 240,
        left: 60,
        right: 60,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        gap: 14,
      }}
    >
      {chunk.map((w, idx) => {
        const isActive = pageStart + idx === activeIdx;
        const pop = isActive ? spring({ frame: Math.max(0, Math.round((t - w.startSec) * fps)), fps, config: { damping: 14 } }) : 0;
        return (
          <span
            key={`${pageStart + idx}-${w.word}`}
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontWeight: 900,
              fontSize: 64,
              textTransform: "uppercase",
              color: isActive ? "#FACC15" : "#FFFFFF",
              textShadow: "0 6px 20px rgba(0,0,0,0.85)",
              transform: `scale(${1 + 0.14 * pop})`,
              display: "inline-block",
            }}
          >
            {w.word}
          </span>
        );
      })}
    </div>
  );
};

export const FacelessReel: React.FC<FacelessReelProps> = ({ audioPath, scenes }) => {
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b0d12" }}>
      {audioPath ? <Audio src={audioPath} /> : null}
      {scenes.map((sc) => {
        const from = Math.max(0, Math.round(sc.startSec * fps));
        const durationInFrames = Math.max(1, Math.round(sc.durationSec * fps));
        return (
          <Sequence key={sc.index} from={from} durationInFrames={durationInFrames}>
            <KenBurnsImage src={sc.imagePath} motion={sc.motion} durationFrames={durationInFrames} />
            <KaraokeCaption words={sc.words} fps={fps} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
