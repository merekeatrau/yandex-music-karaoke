// Two output formats share the same motion; only sizes/positions differ.
//  classic — 4:3, 1000x750
//  wide    — 2:1, 3840x1920 (large LED screen, e.g. 14x7 m)
//  hd      — 16:9, 1920x1080
export type LayoutId = "classic" | "wide" | "hd";

export type Layout = {
  width: number;
  height: number;
  background: "spotlight" | "glow";
  glowFile?: string; // for background "glow"
  fontSize: number; // one size for every line of every song in this format
  textWidth: number; // max block width; long lines wrap into 2 balanced rows
  nextScale: number; // upcoming line, relative to the current one
  nextOpacity: number;
  yCenter: number; // current line (block centre)
  yNext: number; // upcoming line
  yExit: number; // the line leaves upwards to here
  dot: number; // waiting-dots diameter
  intro: { dir: string; cx: number; cy: number; lockupW: number }; // AE pre-render, frames = full video size
  top: { cx: number; cy: number; lockupW: number }; // logo position after the intro
};

export const LAYOUTS: Record<LayoutId, Layout> = {
  classic: {
    width: 1000,
    height: 750,
    background: "spotlight",
    fontSize: 80, // storyboard 320 / 4
    textWidth: 900,
    nextScale: 0.5625, // storyboard 180/320
    nextOpacity: 0.4,
    yCenter: 375,
    yNext: 662,
    yExit: 245,
    dot: 34,
    intro: { dir: "intro", cx: 500, cy: 375, lockupW: 0.42 * 1993 },
    top: { cx: 500, cy: 90, lockupW: 0.25 * 1993 },
  },
  wide: {
    width: 3840,
    height: 1920,
    background: "glow",
    glowFile: "glow.svg",
    // Chosen so the longest line of the project ("Mehri dunyolarga sig‘mas, sinovlarga yengilmas")
    // fits in two balanced rows at ~82% of the width; storyboard size (~300px) would not fit.
    fontSize: 240,
    textWidth: 3300,
    nextScale: 0.376, // storyboard: same words measure 477 vs 1268 px
    nextOpacity: 0.4, // storyboard: next line colour #826802 over the glow
    yCenter: 960,
    yNext: Math.round(0.876 * 1920),
    yExit: 960 - Math.round(0.173 * 1920),
    dot: 86,
    intro: { dir: "intro_wide", cx: 1920, cy: 960, lockupW: 2300 },
    top: { cx: 1920, cy: Math.round(0.1295 * 1920), lockupW: Math.round(0.3555 * 3840) },
  },
  hd: {
    width: 1920,
    height: 1080,
    background: "glow",
    glowFile: "glow_hd.svg",
    // Storyboard: 144px in a 1484 box. One size for the whole video, picked by tools/break_lines.py fit_size:
    // the largest size at which every line of the song fits in <= 2 rows of a 1700 box (chorus repeats 8x,
    // 3-row blocks looked heavy). 134px = 93% of the storyboard size.
    fontSize: 134,
    textWidth: 1700,
    nextScale: 0.45, // storyboard 64.8 / 144
    nextOpacity: 0.4,
    yCenter: 540,
    yNext: 941, // storyboard: next line box 888.8 + 104/2
    yExit: 353,
    dot: 48,
    intro: { dir: "intro_hd", cx: 960, cy: 540, lockupW: 1294 }, // 4K intro scaled x0.5625, centre crop
    top: { cx: 960, cy: 140, lockupW: 771 }, // storyboard: logo 770.6 x 108 at top 86.4
  },
};
