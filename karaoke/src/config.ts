// Composition 4:3 (storyboard frame 4000x3000 scaled 1/4)
export const WIDTH = 1000;
export const HEIGHT = 750;
export const FPS = 30;

export const YELLOW = "#FFFF1A";
export const BG = "#000000";

// ---- Lyrics motion (taken from the AE karaoke project) ----
export const TRANSITION = 0.8; // s, line switch duration (AE: 20 frames @25fps)
export const PREVIEW_FADE = 0.44; // s, fade-in of the upcoming line (AE: 11 frames)
export const LEAD = 0.1; // s, line becomes current slightly before it is sung
export const RUN_GAP = 4; // s, silence that breaks the lyric flow (line leaves, next starts fresh)
export const EXIT_AFTER_END = 0.6; // s, at the end of a run the last line leaves after it is sung

export const FONT_SIZE = 80; // storyboard 320px / 4
export const NEXT_SCALE = 0.5625; // storyboard 180/320 (AE: 54%)
export const NEXT_OPACITY = 0.4; // storyboard 40% (AE: 30%)
export const Y_CENTER = 375;
export const Y_NEXT = 662;
export const Y_EXIT = 245;
// AE keyframes: speed 0, influence 60% on both sides
export const EASE_LINE: [number, number, number, number] = [0.6, 0, 0.4, 1];

// ---- Logo ----
// storyboard logo box 1993x280 units. On top: 498x70px at top 55px.
export const LOGO_TOP = { cx: 500, cy: 90, u: 0.25 };
export const LOGO_INTRO = { cx: 500, cy: 375, u: 0.42 };
export const LOGO_MOVE = 1.0; // s, intro -> top
