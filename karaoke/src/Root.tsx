import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import { Karaoke, KaraokeProps } from "./Karaoke";
import "./Karaoke"; // registers the YS Music Headline font
import { FPS } from "./config";
import { LAYOUTS } from "./layouts";

// Demo for Remotion Studio (no audio). Real songs are passed by scripts/make_karaoke.py via --props.
const DEMO = ["Первая строка песни", "Вторая строка, длиннее первой", "Третья строка", "Четвёртая строка песни"];
const defaultProps: KaraokeProps = {
  audio: "",
  durationSec: 30,
  layout: "hd",
  lines: DEMO.map((text, i) => ({ text, start: 5 + i * 4, end: 8.5 + i * 4 })),
};

const calculateMetadata: CalculateMetadataFunction<KaraokeProps> = ({ props }) => {
  const L = LAYOUTS[props.layout ?? "classic"];
  return { durationInFrames: Math.ceil(props.durationSec * FPS), width: L.width, height: L.height };
};

export const RemotionRoot: React.FC = () => (
  <>
  <Composition
    id="Karaoke"
    component={Karaoke}
    width={LAYOUTS.classic.width}
    height={LAYOUTS.classic.height}
    fps={FPS}
    durationInFrames={Math.ceil(defaultProps.durationSec * FPS)}
    defaultProps={defaultProps}
    calculateMetadata={calculateMetadata}
  />
  </>
);
