import React, { useMemo } from "react";
import { AbsoluteFill, Audio, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/fonts";
import { BG, LOGO_MOVE } from "./config";
import { Dots, dotsIntervals } from "./Dots";
import { LAYOUTS, LayoutId } from "./layouts";
import { Logo } from "./Logo";
import { buildSchedule, Line, Lyrics } from "./Lyrics";

loadFont({ family: "YS Music Headline", url: staticFile("fonts/ys-music-headline-black.woff2"), weight: "900" });

// fontSize: one size for the whole video, chosen by tools/break_lines.py (fits every line in <= 2 rows)
// logo: "en" (Yandex Music, Latin) | "ru" (Яндекс Музыка, Cyrillic)
export type KaraokeProps = { audio: string; durationSec: number; lines: Line[]; layout?: LayoutId; fontSize?: number; logo?: "en" | "ru" };

// The AE logo intro is finished by ~2 s; then the logo goes to the top and the centre is free
const LOGO_MOVE_AFTER_INTRO = 2.6;

export const Karaoke: React.FC<KaraokeProps> = ({ audio, lines, durationSec, layout: layoutId = "classic", fontSize, logo = "en" }) => {
  const L = useMemo(() => ({ ...LAYOUTS[layoutId], fontSize: fontSize ?? LAYOUTS[layoutId].fontSize }), [layoutId, fontSize]);
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const schedule = useMemo(() => buildSchedule(lines, L), [lines, L]);
  // logo goes to the top right after its intro (or earlier if the singing starts very soon)
  const firstLine = schedule[0]?.visibleFrom ?? 1e9;
  const logoMoveStart = Math.max(0, Math.min(LOGO_MOVE_AFTER_INTRO, firstLine - LOGO_MOVE - 0.2));
  // waiting dots in the centre whenever no lyric line is on screen for a while
  const dots = useMemo(
    () => dotsIntervals(schedule.map((s) => ({ from: s.visibleFrom, to: s.visibleTo })), logoMoveStart + LOGO_MOVE, durationSec),
    [schedule, logoMoveStart, durationSec],
  );
  const bgO = interpolate(t, [0, 0.4], [0.33, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: BG, overflow: "hidden" }}>
      {audio ? <Audio src={staticFile(audio)} /> : null}
      {L.background === "spotlight" ? (
        // storyboard 4:3: blurred #E53609 ellipse, rotated 90.74deg
        <Img
          src={staticFile("spotlight.svg")}
          style={{
            position: "absolute",
            width: 3701.39 / 4,
            height: 5054.79 / 4,
            left: 500.14 - 3701.39 / 8,
            top: 373.73 - 5054.79 / 8,
            transform: "rotate(90.74deg)",
            opacity: bgO,
          }}
        />
      ) : (
        // storyboard 2:1: glow.svg (4000x2000, #FF24AF ellipse, -15deg, blur 400)
        <Img src={staticFile(L.glowFile ?? "glow.svg")} style={{ position: "absolute", left: 0, top: 0, width: L.width, height: L.height, opacity: bgO }} />
      )}
      <Logo t={t} moveStart={logoMoveStart} layout={L} logo={logo} />
      <Dots t={t} intervals={dots} cx={L.width / 2} cy={L.yCenter} size={L.dot} />
      <Lyrics schedule={schedule} t={t} layout={L} />
    </AbsoluteFill>
  );
};
