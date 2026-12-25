/**
 * Node icons of flow.handoff: the three office devices the template's first
 * story needed and the line-icon set of `diagram.icon-draw` did not have
 * (`register` = point-of-sale terminal, `router`, `printer`), drawn for
 * ClipForge on the same 100 x 100 grid and stroke style (lists of polylines,
 * no third-party icon pack), plus the diagram icons that fit a party of a
 * business story. A node draws its icon as strokes in its card.
 *
 * Changing a shape or the list changes the frames or the enum of flow.handoff,
 * which needs a new template version (references/new-template.md, "Versões").
 * `diagram.icon-draw` v1 is untouched: if the Lousa dev needs these three, they
 * go into a later version of it, with the same names. The shared icons come from it: v3 of the template
 * draws the shapes of its v2.
 */

import { ellipsePoints, roundedRectPoints, type Pt } from '../../../elements/diagram/path.ts';
import { iconStrokes, ICONS as DIAGRAM_ICONS, type IconName } from '../../../elements/diagram/icon-draw/icons.ts';

export type IconStrokes = Pt[][];

const P = (x: number, y: number): Pt => ({ x, y });
const line = (...coords: [number, number][]): Pt[] => coords.map(([x, y]) => P(x, y));
const rect = (x: number, y: number, w: number, h: number, r = 0): Pt[] => roundedRectPoints(x, y, w, h, r, 5);
const circle = (cx: number, cy: number, r: number): Pt[] => ellipsePoints(cx, cy, r, r, -Math.PI / 2, Math.PI * 2, 28);
const arc = (cx: number, cy: number, r: number, from: number, sweep: number): Pt[] => ellipsePoints(cx, cy, r, r, from, sweep, 20);

const OWN_ICONS = {
  // Point-of-sale terminal: screen on a short neck, base with keys and the cash drawer line.
  register: [rect(24, 10, 52, 34, 4), line([50, 44], [50, 54]), rect(12, 54, 76, 34, 5), line([12, 76], [88, 76]), line([24, 64], [34, 64]), line([45, 64], [55, 64]), line([66, 64], [76, 64])],
  // Router: box with three status lights, two antennas and the signal arcs between them.
  router: [rect(10, 54, 80, 28, 6), line([24, 54], [16, 22]), line([76, 54], [84, 22]), circle(26, 68, 2.6), circle(40, 68, 2.6), circle(54, 68, 2.6), arc(50, 42, 10, (-Math.PI * 3) / 4, Math.PI / 2), arc(50, 42, 20, (-Math.PI * 3) / 4, Math.PI / 2)],
  // Receipt printer: body, the paper going in on top and the printed slip coming out.
  printer: [rect(10, 36, 80, 34, 6), line([28, 36], [28, 12], [72, 12], [72, 36]), line([28, 70], [28, 90], [72, 90], [72, 70]), line([36, 78], [64, 78]), circle(78, 48, 2.6)],
} satisfies Record<string, IconStrokes>;

const SHARED = ['globe', 'code', 'user', 'laptop', 'server', 'database', 'cloud', 'gear', 'browser', 'cpu'] as const;

export const FLOW_ICONS: Record<string, IconStrokes> = {
  ...OWN_ICONS,
  ...Object.fromEntries(SHARED.map((name) => [name, DIAGRAM_ICONS[name]])),
};

export const FLOW_ICON_NAMES: readonly string[] = Object.keys(FLOW_ICONS).sort();

/** The screen of the register icon (100 x 100 grid): filled when the patient comes back ("a tela acende"). */
export const REGISTER_SCREEN = { x: 29, y: 15, w: 42, h: 24 } as const;

/**
 * Icon strokes placed in a `size` box centered on (cx, cy). Unknown names draw nothing. The icons shared with
 * `diagram.icon-draw` are the shapes of its version `iconVersion` (flow.handoff v3 draws those of version 2).
 */
export function iconAt(name: string, cx: number, cy: number, size: number, iconVersion = 1): IconStrokes {
  if ((SHARED as readonly string[]).includes(name)) return iconStrokes(name as IconName, cx - size / 2, cy - size / 2, size, iconVersion);
  const strokes = FLOW_ICONS[name];
  if (!strokes) return [];
  const k = size / 100;
  const x0 = cx - size / 2;
  const y0 = cy - size / 2;
  return strokes.map((stroke) => stroke.map((p) => ({ x: x0 + p.x * k, y: y0 + p.y * k })));
}
