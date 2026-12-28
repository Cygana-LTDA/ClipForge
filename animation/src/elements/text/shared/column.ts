/** Text column shared by the kinetic elements (pure: the manifests import it). */
import { AD_FREE_AREA } from '../../../lint/math.ts';

/**
 * Text column inside the conservative safe area. Centered text stays centered in the frame (680 px
 * around 540); text aligned to the left uses the whole width (810 px from 70).
 */
export const COLUMN = { center: { left: 200, width: 680 }, left: { left: 70, width: 810 } } as const;
export type ColumnAlign = keyof typeof COLUMN;

/** Where a piece goes: an organic post, or an ad, where no app covers AD_FREE_AREA (docs/index.html#animacao-legendas). */
export const AREA_VALUES = ['post', 'ad'] as const;
export type TextArea = (typeof AREA_VALUES)[number];
const AD_COLUMN = { left: AD_FREE_AREA.left, width: AD_FREE_AREA.right - AD_FREE_AREA.left } as const;
/** The column of the horizontal, inside its text area (docs/index.html#formato-video). An ad is only vertical, so `area` changes nothing there. */
export const WIDE_COLUMN = { center: { left: 200, width: 1520 }, left: { left: 140, width: 1580 } } as const;
export const columnOf = (align: ColumnAlign, area: TextArea = 'post', horizontal = false): { left: number; width: number } =>
  horizontal ? WIDE_COLUMN[align] : area === 'ad' ? AD_COLUMN : COLUMN[align];
export const ALIGN_VALUES: ColumnAlign[] = ['center', 'left'];

/** The column of a post for a text whose edge (`left`) or middle (`center`) is at `x`: as wide as the safe area lets it be. */
export function columnAt(align: ColumnAlign, x: number, horizontal = false): { left: number; width: number } {
  const { left: from, width: whole } = columnOf('left', 'post', horizontal);
  const to = from + whole;
  if (align === 'left') return { left: x, width: Math.max(0, to - x) };
  const half = Math.max(0, Math.min(x - from, to - x));
  return { left: x - half, width: 2 * half };
}

/** Left edge of a line of `width` px in the column. */
export function lineLeft(align: ColumnAlign, width: number, area?: TextArea, horizontal?: boolean): number {
  const column = columnOf(align, area, horizontal);
  return align === 'center' ? column.left + (column.width - width) / 2 : column.left;
}
