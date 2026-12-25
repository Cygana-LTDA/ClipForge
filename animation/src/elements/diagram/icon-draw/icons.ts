/**
 * Own line-icon set of `diagram.icon-draw`, drawn for ClipForge on a 100 x 100
 * grid as strokes (lists of polylines), so each icon draws itself line by line.
 * No third-party icon pack: these are original shapes, reviewed in Git like the
 * rest of the package. Developer-flavored on purpose (the "Lousa dev" board).
 *
 * Changing a shape changes the frames of existing revisions that use it (a new
 * element version); adding an icon changes the enum of every entry that lists
 * ICON_NAMES, so it is a new version too.
 */

import { drawSequence, type Sequence } from '../draw.ts';
import { cubicPoints, ellipsePoints, roundedRectPoints, type Pt } from '../path.ts';

export type IconStrokes = Pt[][];

const P = (x: number, y: number): Pt => ({ x, y });
const line = (...coords: [number, number][]): Pt[] => coords.map(([x, y]) => P(x, y));
const rect = (x: number, y: number, w: number, h: number, r = 0): Pt[] => roundedRectPoints(x, y, w, h, r, 5);
const circle = (cx: number, cy: number, r: number): Pt[] => ellipsePoints(cx, cy, r, r, -Math.PI / 2, Math.PI * 2, 36);
const ellipse = (cx: number, cy: number, rx: number, ry: number): Pt[] => ellipsePoints(cx, cy, rx, ry, -Math.PI / 2, Math.PI * 2, 36);
const arc = (cx: number, cy: number, rx: number, ry: number, from: number, sweep: number): Pt[] => ellipsePoints(cx, cy, rx, ry, from, sweep, 24);

/** Joins pieces that share their end/start point into one stroke. */
const join = (...pieces: Pt[][]): Pt[] => pieces.flatMap((piece, i) => (i === 0 ? piece : piece.slice(1)));

function gear(): Pt[] {
  const teeth = 8;
  const out: Pt[] = [];
  for (let i = 0; i < teeth; i++) {
    const center = (i * 2 * Math.PI) / teeth;
    const half = Math.PI / teeth;
    const at = (angle: number, radius: number) => P(50 + radius * Math.cos(angle), 50 + radius * Math.sin(angle));
    out.push(at(center - half * 0.62, 28), at(center - half * 0.38, 39), at(center + half * 0.38, 39), at(center + half * 0.62, 28));
  }
  out.push(out[0]);
  return out;
}

export const ICONS = {
  server: [
    rect(14, 12, 72, 22, 5),
    rect(14, 39, 72, 22, 5),
    rect(14, 66, 72, 22, 5),
    circle(26, 23, 2.6),
    circle(26, 50, 2.6),
    circle(26, 77, 2.6),
    line([58, 23], [76, 23]),
    line([58, 50], [76, 50]),
    line([58, 77], [76, 77]),
  ],
  database: [
    ellipse(50, 22, 32, 11),
    join(line([18, 22], [18, 78]), arc(50, 78, 32, 11, Math.PI, -Math.PI), line([82, 78], [82, 22])),
    arc(50, 60, 32, 11, 0, Math.PI),
    arc(50, 41, 32, 11, 0, Math.PI),
  ],
  cloud: [
    join(
      cubicPoints(P(28, 74), P(10, 74), P(8, 50), P(28, 48)),
      cubicPoints(P(28, 48), P(26, 26), P(58, 18), P(66, 38)),
      cubicPoints(P(66, 38), P(88, 34), P(96, 72), P(74, 74)),
      line([74, 74], [28, 74]),
    ),
  ],
  laptop: [rect(20, 20, 60, 42, 4), join(line([8, 68], [92, 68]), line([88, 78], [12, 78], [8, 68]))],
  browser: [rect(10, 16, 80, 68, 6), line([10, 34], [90, 34]), circle(20, 25, 2.6), circle(29, 25, 2.6), circle(38, 25, 2.6), line([22, 50], [78, 50]), line([22, 62], [60, 62])],
  lock: [rect(22, 44, 56, 40, 6), join(line([32, 44], [32, 32]), arc(50, 32, 18, 18, Math.PI, Math.PI), line([68, 32], [68, 44])), circle(50, 60, 5), line([50, 65], [50, 75])],
  gear: [gear(), circle(50, 50, 11)],
  code: [line([38, 28], [14, 50], [38, 72]), line([62, 28], [86, 50], [62, 72]), line([56, 22], [44, 78])],
  user: [circle(50, 32, 16), join(arc(50, 86, 34, 34, Math.PI, Math.PI), line([84, 86], [16, 86]))],
  cpu: [
    rect(28, 28, 44, 44, 5),
    rect(40, 40, 20, 20, 3),
    line([38, 28], [38, 14]),
    line([50, 28], [50, 14]),
    line([62, 28], [62, 14]),
    line([38, 72], [38, 86]),
    line([50, 72], [50, 86]),
    line([62, 72], [62, 86]),
    line([28, 38], [14, 38]),
    line([28, 50], [14, 50]),
    line([28, 62], [14, 62]),
    line([72, 38], [86, 38]),
    line([72, 50], [86, 50]),
    line([72, 62], [86, 62]),
  ],
  folder: [line([10, 22], [38, 22], [46, 32], [90, 32], [90, 80], [10, 80], [10, 22]), line([10, 44], [90, 44])],
  file: [line([24, 10], [60, 10], [78, 28], [78, 90], [24, 90], [24, 10]), line([60, 10], [60, 28], [78, 28]), line([34, 50], [68, 50]), line([34, 62], [68, 62]), line([34, 74], [56, 74])],
  key: [circle(30, 50, 17), circle(30, 50, 5), line([47, 50], [90, 50]), line([76, 50], [76, 64]), line([87, 50], [87, 60])],
  bug: [
    ellipse(50, 58, 20, 26),
    circle(50, 26, 11),
    line([50, 34], [50, 84]),
    line([30, 48], [12, 38]),
    line([30, 60], [10, 60]),
    line([30, 72], [12, 82]),
    line([70, 48], [88, 38]),
    line([70, 60], [90, 60]),
    line([70, 72], [88, 82]),
    line([44, 17], [38, 6]),
    line([56, 17], [62, 6]),
  ],
  globe: [circle(50, 50, 38), ellipse(50, 50, 16, 38), line([12, 50], [88, 50]), line([18, 30], [82, 30]), line([18, 70], [82, 70])],
} satisfies Record<string, IconStrokes>;

export type IconName = keyof typeof ICONS;

/** Enum values for manifests (sorted, stable). */
export const ICON_NAMES = (Object.keys(ICONS) as IconName[]).slice().sort();

/** Shapes redrawn after version 1 was published: only version 2 of the element draws them. */
const REDRAWN: Partial<Record<IconName, IconStrokes>> = {
  // v1 lacks a corner of the base (the join ate it), so its lower edge runs diagonally.
  laptop: [ICONS.laptop[0], line([8, 68], [92, 68], [88, 78], [12, 78], [8, 68])],
};

/** The icon's strokes placed with its top-left corner at (x, y) in a `size` x `size` square. */
export function iconStrokes(name: IconName, x: number, y: number, size: number, version = 1): IconStrokes {
  const k = size / 100;
  return ((version >= 2 && REDRAWN[name]) || ICONS[name]).map((stroke) => stroke.map((p) => ({ x: x + p.x * k, y: y + p.y * k })));
}

/** The icon's strokes drawn up to `progress` (0..1), with the pencil tip. */
export function iconDrawing(props: { name: IconName; x: number; y: number; size: number }, progress: number, version = 1): Sequence {
  return drawSequence(iconStrokes(props.name, props.x, props.y, props.size, version), progress);
}
