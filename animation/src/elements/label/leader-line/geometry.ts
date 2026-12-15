/** Pure geometry and timing of label.leader-line (no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

export const LEADER_STROKE = 3;
export const LEADER_DOT_RADIUS = 7;
/** Gap between the end of the line and the text. */
export const LEADER_TEXT_GAP = 14;

export type LeaderSide = 'right' | 'left' | 'below' | 'above';

/** Where the text goes relative to the label point: beyond the line, away from the anchor. */
export function leaderSide(anchorX: number, anchorY: number, labelX: number, labelY: number): LeaderSide {
  if (labelX > anchorX) return 'right';
  if (labelX < anchorX) return 'left';
  return labelY >= anchorY ? 'below' : 'above';
}

export function leaderLength(anchorX: number, anchorY: number, labelX: number, labelY: number): number {
  return Math.hypot(labelX - anchorX, labelY - anchorY);
}

/**
 * Line progress (0..1, ease-out over `drawFrames`) and text opacity (fades in
 * over 4 frames once the line arrived). `drawFrames` 0 shows everything.
 */
export function leaderProgress(frame: number, drawFrames: number): { line: number; text: number } {
  if (drawFrames <= 0) return { line: 1, text: 1 };
  return {
    line: interpolate(frame, [0, drawFrames], [0, 1], { easing: Easing.out(Easing.cubic) }),
    text: interpolate(frame, [drawFrames - 2, drawFrames + 2], [0, 1]),
  };
}

/** CSS box of the text for a side: position of the text's near edge and the translate that aligns it. */
export function leaderTextPlacement(side: LeaderSide, labelX: number, labelY: number): { left: number; top: number; transform: string } {
  switch (side) {
    case 'right':
      return { left: labelX + LEADER_TEXT_GAP, top: labelY, transform: 'translate(0, -50%)' };
    case 'left':
      return { left: labelX - LEADER_TEXT_GAP, top: labelY, transform: 'translate(-100%, -50%)' };
    case 'below':
      return { left: labelX, top: labelY + LEADER_TEXT_GAP, transform: 'translate(-50%, 0)' };
    case 'above':
      return { left: labelX, top: labelY - LEADER_TEXT_GAP, transform: 'translate(-50%, -100%)' };
  }
}
