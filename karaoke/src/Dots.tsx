import React from "react";
import { YELLOW } from "./config";

// "Waiting" dots shown while no lyrics are on screen (reference: user's screen recording).
// Measured from the reference: 4 dots, centre spacing 1.45 x diameter; a raised-cosine wave with
// period 2.2 s runs through them with 0.3 s delay per dot; at the top a dot is lifted by ~1 diameter
// and fully bright, and it is ~1.29x larger halfway up/down.
const MID_SCALE = 1.29;
const PERIOD = 2.2;
const DELAY = 0.3;
const IDLE = 0.5; // s, dots stay still after appearing, then the wave starts
const OPACITY_REST = 0.3;
const FADE_IN = 0.5;
const FADE_OUT = 0.35;

export type DotsInterval = { from: number; to: number };

export const Dots: React.FC<{ t: number; intervals: DotsInterval[]; cx: number; cy: number; size: number }> = ({ t, intervals, cx, cy, size: DOT }) => {
  const SPACING = DOT * 1.45;
  const LIFT = DOT * 0.98;
  const iv = intervals.find((i) => t >= i.from && t <= i.to);
  if (!iv) return null;
  const local = t - iv.from;
  const env = Math.max(0, Math.min(1, local / FADE_IN, (iv.to - t) / FADE_OUT));
  if (env <= 0) return null;
  return (
    <>
      {[0, 1, 2, 3].map((k) => {
        const p = local - IDLE - k * DELAY;
        const h = p <= 0 ? 0 : (1 - Math.cos((2 * Math.PI * p) / PERIOD)) / 2; // 0 rest .. 1 top
        const scale = 1 + (MID_SCALE - 1) * Math.sin(Math.PI * h);
        const x = cx + (k - 1.5) * SPACING;
        const y = cy - LIFT * h + LIFT / 2; // the wave is centred vertically around cy
        return (
          <div
            key={k}
            style={{
              position: "absolute",
              left: x - DOT / 2,
              top: y - DOT / 2,
              width: DOT,
              height: DOT,
              borderRadius: "50%",
              background: YELLOW,
              opacity: env * (OPACITY_REST + (1 - OPACITY_REST) * h),
              transform: `scale(${scale})`,
            }}
          />
        );
      })}
    </>
  );
};

/** Intervals with nothing on screen long enough to show the dots. */
export const dotsIntervals = (
  visible: { from: number; to: number }[],
  introEnd: number,
  songEnd: number,
  minGap = 3,
): DotsInterval[] => {
  const spans = [...visible].sort((a, b) => a.from - b.from);
  const out: DotsInterval[] = [];
  let free = introEnd;
  for (const s of spans) {
    if (s.from - free >= minGap) out.push({ from: free + 0.2, to: s.from - 0.05 });
    free = Math.max(free, s.to);
  }
  if (songEnd - free >= minGap) out.push({ from: free + 0.2, to: songEnd - 0.3 });
  return out;
};
