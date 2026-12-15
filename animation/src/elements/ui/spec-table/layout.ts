/** Spec table geometry and timing (pure, no React), in 1080 × 1920 px. */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

/**
 * From x 130 to x 880: the right edge is the 200 px conservative right margin
 * (platform buttons), so even text centered in the last column never warns;
 * the label column on the left reads first anyway.
 */
export const TABLE_LEFT = 130;
export const TABLE_RIGHT = 880;
export const TABLE_WIDTH = TABLE_RIGHT - TABLE_LEFT;
export const LABEL_SHARE = 0.32;
export const HEADER_HEIGHT = 92;
export const ROW_HEIGHT = 84;
/** Frames between two rows coming in. */
export const ROW_STAGGER = 4;
export const ROW_ENTER = 8;

export interface TableLayout {
  left: number;
  width: number;
  labelWidth: number;
  /** Left edge and width of each value column. */
  columns: { left: number; width: number }[];
  headerTop: number;
  rowTops: number[];
  bottom: number;
}

export function tableLayout(columnCount: number, rowCount: number, top: number): TableLayout {
  const labelWidth = Math.round(TABLE_WIDTH * LABEL_SHARE);
  const columnWidth = (TABLE_WIDTH - labelWidth) / columnCount;
  const columns = Array.from({ length: columnCount }, (_, i) => ({ left: TABLE_LEFT + labelWidth + i * columnWidth, width: columnWidth }));
  const rowTops = Array.from({ length: rowCount }, (_, i) => top + HEADER_HEIGHT + i * ROW_HEIGHT);
  return { left: TABLE_LEFT, width: TABLE_WIDTH, labelWidth, columns, headerTop: top, rowTops, bottom: top + HEADER_HEIGHT + rowCount * ROW_HEIGHT };
}

/** Row entrance (header is row −1, at frame 0): fade and 16 px rise, staggered. */
export function rowReveal(frame: number, row: number): { opacity: number; dy: number } {
  const start = (row + 1) * ROW_STAGGER;
  return {
    opacity: interpolate(frame, [start, start + ROW_ENTER], [0, 1]),
    dy: interpolate(frame, [start, start + ROW_ENTER], [16, 0], { easing: Easing.out(Easing.cubic) }),
  };
}

/** Highlight of the column: grows from its center (scaleY) over 8 frames from `at`; the crown pops 6 frames later. */
export function highlightState(frame: number, at: number): { column: number; crown: number } {
  return {
    column: interpolate(frame, [at, at + 8], [0, 1], { easing: Easing.out(Easing.cubic) }),
    crown: frame < at + 6 ? 0 : interpolate(frame, [at + 6, at + 12], [0.4, 1], { easing: Easing.out(Easing.back(2.4)) }),
  };
}

/** Cell value for a column: the row's value at that index, '' when the row has fewer values. */
export function cellValue(values: readonly string[], column: number): string {
  return values[column] ?? '';
}
