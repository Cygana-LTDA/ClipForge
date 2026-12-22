/**
 * What can be drawn on the face of a solid (pure): shapes in the px of that face, corner at the top left. They are data
 * and not SVG because each point goes through the camera: a rounded rectangle on a tilted face is no longer one.
 */
import type { Pt } from '../../diagram/path.ts';

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
  r?: number;
}

export type Mark =
  | { kind: 'area'; points: readonly Pt[]; fill: string }
  | { kind: 'line'; points: readonly Pt[]; color: string; width: number }
  /** Small boxes standing on the face, as keys or ports; list the far ones first. */
  | { kind: 'raised'; items: readonly Rect[]; h: number; top: string; side: string }
  /** One line in the title face of the brand; (x, y) is the start of the baseline. `prop` marks it for the lint. */
  | { kind: 'text'; text: string; x: number; y: number; size: number; color: string; prop: string };

/** Corner steps: enough for no straight piece to be seen at the size the corner is drawn. */
const steps = (r: number) => (r < 8 ? 2 : r < 20 ? 4 : 8);

/** Clockwise from the top left corner. */
export function roundedRect({ x, y, w, h, r = 0 }: Rect): Pt[] {
  if (r <= 0) return [{ x, y }, { x: x + w, y }, { x: x + w, y: y + h }, { x, y: y + h }];
  const radius = Math.min(r, w / 2, h / 2);
  const count = steps(radius);
  return ([
    [x + radius, y + radius, 180],
    [x + w - radius, y + radius, 270],
    [x + w - radius, y + h - radius, 0],
    [x + radius, y + h - radius, 90],
  ] as const).flatMap(([cx, cy, from]) =>
    Array.from({ length: count + 1 }, (_, i) => {
      const angle = ((from + (90 * i) / count) * Math.PI) / 180;
      return { x: cx + Math.cos(angle) * radius, y: cy + Math.sin(angle) * radius };
    }),
  );
}

export function circle(x: number, y: number, r: number, sides = r < 20 ? 24 : 48): Pt[] {
  return Array.from({ length: sides }, (_, i) => ({ x: x + Math.cos((i * 2 * Math.PI) / sides) * r, y: y + Math.sin((i * 2 * Math.PI) / sides) * r }));
}

export const rect = (x: number, y: number, w: number, h: number, fill: string, r = 0): Mark => ({ kind: 'area', points: roundedRect({ x, y, w, h, r }), fill });
export const disc = (x: number, y: number, r: number, fill: string): Mark => ({ kind: 'area', points: circle(x, y, r), fill });
export const line = (points: readonly (readonly [number, number])[], color: string, width: number): Mark => ({ kind: 'line', points: points.map(([x, y]) => ({ x, y })), color, width });
export const times = <T,>(count: number, item: (index: number) => T): T[] => Array.from({ length: count }, (_, index) => item(index));
