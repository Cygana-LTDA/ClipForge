/** Pure layout and timeline of diagram.bit-boxes (no React), in px of the frame. */

import type { DrawEvent } from '../draw.ts';
import { roundedRectPoints, type Pt } from '../path.ts';

export interface BitArea {
  x: number;
  y: number;
  /** Width the rows are centered in and wrapped to. */
  maxWidth: number;
  boxSize: number;
  gap: number;
  /** A larger gap after every `groupSize` boxes (a byte, a nibble); 0 = none. */
  groupSize: number;
  groupGap: number;
}

export interface BitBox {
  left: number;
  top: number;
  row: number;
}

export interface BitHighlightInput {
  from: number;
  to: number;
  color: string;
  label?: string;
}

export interface HighlightSegment {
  left: number;
  top: number;
  width: number;
  height: number;
}

export const HIGHLIGHT_PAD = 9;
/** Vertical room under a row of boxes for a highlight label. */
export const LABEL_ROOM = 70;
/** Frames one box takes to draw, and between a box and the next highlight. */
export const BOX_DRAW_FRAMES = 8;
export const HIGHLIGHT_FRAMES = 14;
export const HIGHLIGHT_GAP = 10;

/** Boxes of a row of `count` positions are laid out left to right; rows wrap greedily at `maxWidth` and are centered. */
export function bitLayout(count: number, area: BitArea): { boxes: BitBox[]; rows: number } {
  const step = (index: number) => area.boxSize + (area.groupSize > 0 && (index + 1) % area.groupSize === 0 ? area.groupGap : area.gap);
  const rowsOf: number[][] = [];
  let current: number[] = [];
  let width = 0;
  for (let i = 0; i < count; i++) {
    const needed = width + area.boxSize;
    if (current.length > 0 && needed > area.maxWidth) {
      rowsOf.push(current);
      current = [];
      width = 0;
    }
    current.push(i);
    width += step(i);
  }
  if (current.length > 0) rowsOf.push(current);
  const boxes: BitBox[] = Array.from({ length: count }, () => ({ left: 0, top: 0, row: 0 }));
  rowsOf.forEach((indexes, row) => {
    // The trailing gap of the last box is not part of the row's visible width.
    const rowWidth = indexes.reduce((sum, i) => sum + step(i), 0) - (step(indexes[indexes.length - 1]) - area.boxSize);
    let cursor = area.x + (area.maxWidth - rowWidth) / 2;
    for (const i of indexes) {
      boxes[i] = { left: cursor, top: area.y + row * (area.boxSize + LABEL_ROOM), row };
      cursor += step(i);
    }
  });
  return { boxes, rows: rowsOf.length };
}

export function boxPath(box: BitBox, size: number): Pt[] {
  return roundedRectPoints(box.left, box.top, size, size, Math.round(size * 0.14), 5);
}

/** Rectangles that surround boxes from..to, one per row the range crosses. */
export function highlightSegments(boxes: readonly BitBox[], from: number, to: number, size: number): HighlightSegment[] {
  const first = Math.max(0, Math.min(from, to));
  const last = Math.min(boxes.length - 1, Math.max(from, to));
  const segments: HighlightSegment[] = [];
  let i = first;
  while (i <= last) {
    let j = i;
    while (j + 1 <= last && boxes[j + 1].row === boxes[i].row) j++;
    segments.push({
      left: boxes[i].left - HIGHLIGHT_PAD,
      top: boxes[i].top - HIGHLIGHT_PAD,
      width: boxes[j].left + size - boxes[i].left + 2 * HIGHLIGHT_PAD,
      height: size + 2 * HIGHLIGHT_PAD,
    });
    i = j + 1;
  }
  return segments;
}

export function segmentPath(segment: HighlightSegment): Pt[] {
  return roundedRectPoints(segment.left, segment.top, segment.width, segment.height, 14, 6);
}

export interface BitTiming {
  /** Frames between the start of one box and the next. */
  revealFrames: number;
}

export function boxStart(index: number, timing: BitTiming): number {
  return index * timing.revealFrames;
}

/** Start of highlight `k`: after the last box is drawn, one after another. */
export function highlightStart(k: number, count: number, timing: BitTiming): number {
  return boxStart(Math.max(0, count - 1), timing) + BOX_DRAW_FRAMES + HIGHLIGHT_GAP + k * (HIGHLIGHT_FRAMES + HIGHLIGHT_GAP);
}

export function bitDuration(count: number, highlights: number, timing: BitTiming): number {
  const boxesEnd = boxStart(Math.max(0, count - 1), timing) + BOX_DRAW_FRAMES;
  return highlights === 0 ? Math.max(1, boxesEnd) : highlightStart(highlights - 1, count, timing) + HIGHLIGHT_FRAMES;
}

/** Every stroke with its window (pencil tip and tests). */
export function bitEvents(boxes: readonly BitBox[], highlights: readonly BitHighlightInput[], size: number, timing: BitTiming): DrawEvent[] {
  const out: DrawEvent[] = boxes.map((box, i) => ({ start: boxStart(i, timing), frames: BOX_DRAW_FRAMES, path: boxPath(box, size) }));
  highlights.forEach((h, k) => {
    const segments = highlightSegments(boxes, h.from, h.to, size);
    const start = highlightStart(k, boxes.length, timing);
    // A range that wraps draws its segments one after the other inside the same window.
    segments.forEach((segment, s) => out.push({ start: start + (s * HIGHLIGHT_FRAMES) / segments.length, frames: HIGHLIGHT_FRAMES / segments.length, path: segmentPath(segment) }));
  });
  return out;
}

/** Characters shown, one per box. */
export function bitChars(bits: string): string[] {
  return [...bits];
}

/** Cross-field rules a prop schema cannot express: a highlight must lie inside the boxes. Null when valid. */
export function highlightProblem(count: number, highlights: readonly Pick<BitHighlightInput, 'from' | 'to'>[] | undefined): string | null {
  for (const [k, h] of (highlights ?? []).entries()) {
    if (h.from > h.to) return `o destaque ${k} vai do quadrado ${h.from} até ${h.to}; "from" não pode passar de "to".`;
    if (h.to >= count) return `o destaque ${k} chega ao quadrado ${h.to}, mas há só ${count} quadrados (0 a ${count - 1}).`;
  }
  return null;
}
