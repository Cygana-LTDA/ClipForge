/**
 * Zones of the tech-stage frame (pure, no React), in 1080 × 1920 px.
 *
 * - Caption: progressive, block center 370 (~19%).
 * - Stage: 25–70%. Devices stand on one baseline (1130) so a phone and a
 *   laptop side by side line up; their labels sit below, ending above y 1240
 *   (the conservative bottom margin of critical text, docs/motor-animacao.md
 *   §6.10), so labels never warn.
 * - Source line: top 1440 (75%), two lines end at ~1500, above the 1580
 *   minimum margin.
 * - Mascot: bottom corner, 1560–1780 at the default size (75–100%).
 */

import type { DeviceKind } from '../../elements/ui/device-mock/manifest.ts';

export const DEVICE_BASELINE = 1130;
export const DEVICE_GAP = 60;
export const LABEL_LINE_TOP = DEVICE_BASELINE + 14;
export const LABEL_LINE_BOTTOM = DEVICE_BASELINE + 46;
export const CHIP_Y = DEVICE_BASELINE + 54;
export const LABEL_SIZE = 26;
export const FOOTNOTE_TOP = 1440;
export const FOOTNOTE_SIZE = 26;
export const TABLE_TOP = 560;
export const MASCOT_SIZE = 220;

/** Width of each device: one alone is larger; two share ~900 px with a 60 px gap. */
export function deviceWidths(kinds: readonly DeviceKind[]): number[] {
  if (kinds.length === 1) return [kinds[0] === 'phone' ? 320 : 760];
  const [a, b] = kinds;
  if (a === 'phone' && b === 'phone') return [280, 280];
  if (a === 'laptop' && b === 'laptop') return [420, 420];
  return kinds.map((kind) => (kind === 'phone' ? 260 : 520));
}

/** Horizontal centers of the devices, the group centered on 540. */
export function deviceCenters(widths: readonly number[]): number[] {
  const total = widths.reduce((sum, w) => sum + w, 0) + DEVICE_GAP * (widths.length - 1);
  let cursor = 540 - total / 2;
  return widths.map((w) => {
    const center = cursor + w / 2;
    cursor += w + DEVICE_GAP;
    return center;
  });
}

/** Device i enters 6 frames after device i − 1; its label 14 frames after the device. */
export const DEVICE_STAGGER = 6;
export const DEVICE_ENTER = 12;
export const LABEL_DELAY = 14;
export const LABEL_DRAW = 10;
