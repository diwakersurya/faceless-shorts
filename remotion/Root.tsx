import React from "react";
import { Composition } from "remotion";
import { FacelessReel, type FacelessReelProps } from "./FacelessReel";

const defaultProps: FacelessReelProps = {
  title: "Faceless Reel",
  audioPath: "",
  scenes: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="FacelessReel"
      component={FacelessReel}
      durationInFrames={900}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
    />
  );
};
