import React from "react";
import { Easing } from "remotion";
import { EASE_LINE, EXIT_AFTER_END, LEAD, PREVIEW_FADE, RUN_GAP, TRANSITION, YELLOW } from "./config";
import { Layout } from "./layouts";

// rows: designer-style line breaks computed by tools/break_lines.py (real font metrics); else auto wrap
export type Line = { text: string; start: number; end: number; rows?: string[] };

type Phase = { from: number; to: number; y: [number, number]; s: [number, number]; o: [number, number] };

const ease = Easing.bezier(...EASE_LINE);

/** Build per-line keyframe phases from sung timings (same logic as the hand-keyed AE comp). */
export const buildSchedule = (lines: Line[], L: Layout) => {
  const { yCenter: Y_CENTER, yNext: Y_NEXT, yExit: Y_EXIT, nextScale: NEXT_SCALE, nextOpacity: NEXT_OPACITY } = L;
  const sw = lines.map((l) => l.start - LEAD); // moment the line is fully "current"
  return lines.map((l, i) => {
    const prevInRun = i > 0 && l.start - lines[i - 1].end < RUN_GAP;
    const nextInRun = i < lines.length - 1 && lines[i + 1].start - l.end < RUN_GAP;
    const dIn = prevInRun ? Math.min(TRANSITION, 0.7 * (sw[i] - sw[i - 1])) : TRANSITION;
    const phases: Phase[] = [];
    if (prevInRun) {
      // upcoming line: fades in below while the previous line arrives in the centre
      const dPrev = Math.min(PREVIEW_FADE, dIn);
      const pEnd = sw[i - 1];
      phases.push({ from: pEnd - dPrev, to: pEnd, y: [Y_NEXT, Y_NEXT], s: [NEXT_SCALE, NEXT_SCALE], o: [0, NEXT_OPACITY] });
      phases.push({ from: sw[i] - dIn, to: sw[i], y: [Y_NEXT, Y_CENTER], s: [NEXT_SCALE, 1], o: [NEXT_OPACITY, 1] });
    } else {
      // first line of a run: plain fade-in in the centre
      phases.push({ from: sw[i] - TRANSITION, to: sw[i], y: [Y_CENTER, Y_CENTER], s: [1, 1], o: [0, 1] });
    }
    let exitFrom: number, exitTo: number;
    if (nextInRun) {
      const dOut = Math.min(TRANSITION, 0.7 * (sw[i + 1] - sw[i]));
      exitFrom = sw[i + 1] - dOut;
      exitTo = sw[i + 1];
    } else {
      exitFrom = l.end + EXIT_AFTER_END;
      exitTo = exitFrom + TRANSITION;
    }
    phases.push({ from: exitFrom, to: exitTo, y: [Y_CENTER, Y_EXIT], s: [1, 1], o: [1, 0] });
    return { line: l, phases, visibleFrom: phases[0].from, visibleTo: exitTo };
  });
};

const stateAt = (phases: Phase[], t: number) => {
  // before the first phase -> its start values; between phases -> hold last end values
  let cur = { y: phases[0].y[0], s: phases[0].s[0], o: phases[0].o[0] };
  for (const p of phases) {
    if (t < p.from) break;
    const k = ease(Math.min(1, (t - p.from) / Math.max(1e-6, p.to - p.from)));
    cur = { y: p.y[0] + (p.y[1] - p.y[0]) * k, s: p.s[0] + (p.s[1] - p.s[0]) * k, o: p.o[0] + (p.o[1] - p.o[0]) * k };
  }
  return cur;
};

export const Lyrics: React.FC<{ schedule: ReturnType<typeof buildSchedule>; t: number; layout: Layout }> = ({ schedule, t, layout }) => (
  <>
    {schedule
      .filter((s) => t >= s.visibleFrom && t <= s.visibleTo)
      .map((s, i) => {
        const st = stateAt(s.phases, t);
        if (st.o <= 0.001) return null;
        return (
          <div
            key={s.line.start + ":" + i}
            style={{
              position: "absolute",
              left: "50%",
              top: st.y,
              width: layout.textWidth,
              transform: `translate(-50%, -50%) scale(${st.s})`,
              opacity: st.o,
              color: YELLOW,
              fontFamily: "YS Music Headline",
              fontWeight: 900,
              fontSize: layout.fontSize,
              lineHeight: 0.9,
              textAlign: "center",
              textWrap: "balance",
              whiteSpace: s.line.rows ? "nowrap" : undefined,
              fontFeatureSettings: '"liga" 0, "calt" 0',
            }}
          >
            {s.line.rows
              ? s.line.rows.map((r, k) => (
                  <React.Fragment key={k}>
                    {k > 0 && <br />}
                    {r}
                  </React.Fragment>
                ))
              : s.line.text}
          </div>
        );
      })}
  </>
);
