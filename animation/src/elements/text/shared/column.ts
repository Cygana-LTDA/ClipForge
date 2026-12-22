/** Text column shared by the kinetic elements (pure: the manifests import it). */

/**
 * Text column inside the conservative safe area. Centered text stays centered in the frame (680 px
 * around 540); text aligned to the left uses the whole width (810 px from 70).
 */
export const COLUMN = { center: { left: 200, width: 680 }, left: { left: 70, width: 810 } } as const;
export type ColumnAlign = keyof typeof COLUMN;
export const ALIGN_VALUES: ColumnAlign[] = ['center', 'left'];

/** Left edge of a line of `width` px in the column. */
export function lineLeft(align: ColumnAlign, width: number): number {
  const column = COLUMN[align];
  return align === 'center' ? column.left + (column.width - width) / 2 : column.left;
}
