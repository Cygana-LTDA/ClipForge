/** Neutral inks of the chart on each ground of the brand (pure). */
import type { ResolvedSurface } from '../../../brand/surfaces.ts';
import { contrastRatio, relativeLuminance } from '../../../lint/math.ts';

export interface ChartInk {
  grid: string;
  tickPassed: string;
  tickFuture: string;
  /** Axis labels the line has not reached yet. */
  tickLabelFuture: string;
  scaleLabel: string;
  /** Middle of the head of the line, and the core of its glow. */
  head: string;
}

/** The ink of v1, and of every version on `dark`. */
export const CHART_INK: ChartInk = {
  grid: '#3A3A3A',
  tickPassed: '#C8C8C8',
  tickFuture: '#5C5C5C',
  /**
   * Lighter than the tick stroke because it is text: the layout lint measured #5C5C5C at 2.93:1 on the
   * rendered background (lint.contrast.low). #858585 is the dimmest gray that
   * keeps ≥ 5.0:1 (above the 4.5:1 minimum plus the +0.5 "near" band) while
   * staying clearly dimmer than tickPassed. Do not darken it below that.
   */
  tickLabelFuture: '#858585',
  scaleLabel: '#9C9C9C',
  head: '#FFFFFF',
};

/** Contrast of a small text that the lint does not call near the minimum, with room for the grain and the texture of the ground. */
const READS = 5.7;
const rgb = (hex: string) => [1, 3, 5].map((i) => Number.parseInt(hex.slice(i, i + 2), 16));
const light = (hex: string) => { const [r, g, b] = rgb(hex); return relativeLuminance(r, g, b); };
export const contrastOf = (a: string, b: string) => contrastRatio(light(a), light(b));

/** `ink` gone a part of the way to `ground`. */
function toward(ink: string, ground: string, part: number): string {
  const [from, to] = [rgb(ink), rgb(ground)];
  return `#${from.map((v, i) => Math.round(v + (to[i] - v) * part).toString(16).padStart(2, '0')).join('')}`.toUpperCase();
}

/** The dimmest step of the ink that still reads as small text; the ink itself on a ground where no step does. */
export function dimmed(ink: string, ground: string, least = READS): string {
  for (let part = 60; part > 0; part -= 5) {
    const color = toward(ink, ground, part / 100);
    if (contrastOf(color, ground) >= least) return color;
  }
  return ink;
}

export function chartInk({ name, ground, ink, inkSoft }: Pick<ResolvedSurface, 'name' | 'ground' | 'ink' | 'inkSoft'>): ChartInk {
  if (name === 'dark') return CHART_INK;
  const quiet = dimmed(ink, ground);
  return { grid: toward(ink, ground, 0.75), tickPassed: inkSoft, tickFuture: toward(ink, ground, 0.6), tickLabelFuture: quiet, scaleLabel: quiet, head: ink };
}
