/** Pure layout and timeline of diagram.table-draw (no React), in px of the frame. */

import { drawSequence, ramp, type Sequence } from '../draw.ts';
import type { Pt } from '../path.ts';

export interface TableArea {
  x: number;
  y: number;
  width: number;
  rowHeight: number;
}

export interface TableGeometry {
  /** Left edge of each column and the shared width. */
  columnLefts: number[];
  columnWidth: number;
  /** Width of each column: all the same without `weights`. */
  columnWidths: number[];
  /** Top of each row; index 0 is the header. */
  rowTops: number[];
  bottom: number;
  right: number;
}

/** `weights` (one per column) share the width in proportion; without them the columns are equal. */
export function tableGeometry(columnCount: number, rowCount: number, area: TableArea, weights?: readonly number[]): TableGeometry {
  const columnWidth = area.width / columnCount;
  const total = weights?.reduce((sum, w) => sum + w, 0) ?? 0;
  const columnWidths = Array.from({ length: columnCount }, (_, j) => (weights ? (area.width * weights[j]) / total : columnWidth));
  return {
    columnLefts: Array.from({ length: columnCount }, (_, j) => (weights ? area.x + columnWidths.slice(0, j).reduce((sum, w) => sum + w, 0) : area.x + j * columnWidth)),
    columnWidth,
    columnWidths,
    rowTops: Array.from({ length: rowCount + 1 }, (_, i) => area.y + i * area.rowHeight),
    bottom: area.y + (rowCount + 1) * area.rowHeight,
    right: area.x + area.width,
  };
}

/** Columns of the horizontal follow their longest text, so a column of numbers leaves its width to a column of names. */
export function columnWeights(columns: readonly string[], rows: readonly { cells: readonly string[] }[]): number[] {
  return columns.map((name, j) => 3 + Math.max(5, name.length, ...rows.map((row) => cellText(row.cells, j).length)));
}

/**
 * The grid as strokes, in drawing order: the outer box, the rule under the
 * header, the row rules, then the column rules. They are drawn one after the
 * other, so the pencil runs through the whole grid once.
 */
export function gridStrokes(geometry: TableGeometry, area: TableArea): Pt[][] {
  const left = area.x;
  const top = area.y;
  const strokes: Pt[][] = [
    [
      { x: left, y: top },
      { x: geometry.right, y: top },
      { x: geometry.right, y: geometry.bottom },
      { x: left, y: geometry.bottom },
      { x: left, y: top },
    ],
  ];
  for (let i = 1; i < geometry.rowTops.length; i++) {
    const y = geometry.rowTops[i];
    strokes.push([
      { x: left, y },
      { x: geometry.right, y },
    ]);
  }
  for (let j = 1; j < geometry.columnLefts.length; j++) {
    const x = geometry.columnLefts[j];
    strokes.push([
      { x, y: top },
      { x, y: geometry.bottom },
    ]);
  }
  return strokes;
}

export interface TableTiming {
  /** Frames to draw the whole grid. */
  drawFrames: number;
  /** Frames between one cell's text and the next. */
  cellFrames: number;
}

/** The text of a cell, header cells first (index 0..columns-1), then row by row. */
export function cellIndex(row: number, column: number, columnCount: number): number {
  return (row + 1) * columnCount + column;
}

/** Cell fade-in: starts after the grid is drawn, one cell every `cellFrames`, each over 6 frames. */
export function cellOpacity(frame: number, index: number, timing: TableTiming): number {
  const start = timing.drawFrames + index * timing.cellFrames;
  return ramp(frame, start, start + 6);
}

/** Natural length of the whole drawing, frames. */
export function tableDuration(columnCount: number, rowCount: number, timing: TableTiming): number {
  return Math.max(1, timing.drawFrames + (rowCount + 1) * columnCount * timing.cellFrames + 6);
}

/** A cell value: the row's text at that column, '' when the row has fewer cells (extra cells are not shown). */
export function cellText(cells: readonly string[], column: number): string {
  return cells[column] ?? '';
}

export function gridSequence(geometry: TableGeometry, area: TableArea, progress: number): Sequence {
  return drawSequence(gridStrokes(geometry, area), progress);
}

/** Layout area of a table placed at (x, y) and `width` px wide. */
export function tableArea(props: { rowHeight: number }, x: number, y: number, width: number): TableArea {
  return { x, y, width, rowHeight: props.rowHeight };
}
