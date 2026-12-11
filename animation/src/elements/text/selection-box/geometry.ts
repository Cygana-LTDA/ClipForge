/**
 * Geometry and entrance of the Figma-style selection box (pure, no React).
 *
 * The outline is 3 px: the F1 minimum stroke in 1080 × 1920 (the layout lint
 * blocks thinner strokes). Handles are squares centered on the corners of the
 * outline, the way a design tool draws a selected frame.
 */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

export const SELECTION_STROKE = 3;
export const SELECTION_HANDLE = 16;

export interface Box {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface SelectionGeometry {
  /** Outline box (outside edge), already grown by `pad` around the area. */
  outline: Box;
  /** Corner handles, top-left, top-right, bottom-right, bottom-left. */
  handles: Box[];
}

/** Outline `pad` px around the area and 4 corner handles of `handle` px. */
export function selectionGeometry(area: Box, pad: number, handle: number = SELECTION_HANDLE): SelectionGeometry {
  const outline: Box = { left: area.left - pad, top: area.top - pad, width: area.width + 2 * pad, height: area.height + 2 * pad };
  const half = handle / 2;
  const right = outline.left + outline.width;
  const bottom = outline.top + outline.height;
  const corners: [number, number][] = [
    [outline.left, outline.top],
    [right, outline.top],
    [right, bottom],
    [outline.left, bottom],
  ];
  return { outline, handles: corners.map(([x, y]) => ({ left: x - half, top: y - half, width: handle, height: handle })) };
}

/**
 * Entrance at a frame relative to the moment the box appears: it snaps in
 * from 112% to 100% with an ease-out and fades in over the first 3 frames.
 * Before 0 it is hidden; with `enterFrames` 0 it is static.
 */
export function selectionReveal(frame: number, enterFrames: number): { visible: boolean; scale: number; opacity: number } {
  if (frame < 0) return { visible: false, scale: 1, opacity: 0 };
  if (enterFrames <= 0) return { visible: true, scale: 1, opacity: 1 };
  return {
    visible: true,
    scale: interpolate(frame, [0, enterFrames], [1.12, 1], { easing: Easing.out(Easing.cubic) }),
    opacity: interpolate(frame, [0, Math.min(3, enterFrames)], [0, 1]),
  };
}
