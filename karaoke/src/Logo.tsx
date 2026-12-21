import React from "react";
import { Easing, Img, interpolate, staticFile } from "remotion";
import { LOGO_MOVE } from "./config";
import { Layout } from "./layouts";

// Logo intro is pre-rendered from After Effects (logo_ae_en.aep, comp `logo_en`) at the full video size:
// public/<layout.intro.dir>/i_000..i_089.png — 30 fps, transparent background, lockup centred at
// layout.intro. After the intro the last frame is held and moved/scaled to layout.top.
const INTRO_FRAMES = 90;
const INTRO_FPS = 30;

// logo: "en" — Yandex ✷ Music (Latin, e.g. Uzbekistan), "ru" — Яндекс ✷ Музыка (Cyrillic, e.g. Kazakhstan).
// Cyrillic intros live next to the Latin ones with the suffix _ru (same animation and scale, own centring).
type Props = { t: number; moveStart: number; layout: Layout; logo?: "en" | "ru" };

export const Logo: React.FC<Props> = ({ t, moveStart, layout, logo = "en" }) => {
  const { intro, top, width, height } = layout;
  const k = interpolate(t, [moveStart, moveStart + LOGO_MOVE], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.6, 0, 0.4, 1),
  });
  const cx = intro.cx + (top.cx - intro.cx) * k;
  const cy = intro.cy + (top.cy - intro.cy) * k;
  const scale = 1 + (top.lockupW / intro.lockupW - 1) * k;
  const frame = Math.min(INTRO_FRAMES - 1, Math.max(0, Math.round(t * INTRO_FPS)));

  return (
    <Img
      src={staticFile(`${intro.dir}${logo === "ru" ? "_ru" : ""}/i_${String(frame).padStart(3, "0")}.png`)}
      style={{
        position: "absolute",
        left: 0,
        top: 0,
        width,
        height,
        transformOrigin: `${intro.cx}px ${intro.cy}px`,
        transform: `translate(${cx - intro.cx}px, ${cy - intro.cy}px) scale(${scale})`,
      }}
    />
  );
};
