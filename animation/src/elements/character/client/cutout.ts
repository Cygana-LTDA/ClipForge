/** What every standing character shares to be cut out: its canvases, its silhouette in one color and its shadow laid on the floor. */
import type { Pt } from '../../diagram/path.ts';
import { canvas, type Ctx } from './cast/canvas.ts';

export type Sheet = (name: string, width: number, height: number) => Ctx;

/** Canvases that live as long as the page; sized only when the size changes, and always cleared. Each kind of character has its own. */
export function sheets(): { sheet: Sheet; kept: (name: string) => Ctx } {
  const layers = new Map<string, Ctx>();
  const sheet: Sheet = (name, width, height) => {
    let c = layers.get(name);
    if (!c) layers.set(name, (c = canvas(width, height)));
    if (c.canvas.width !== width || c.canvas.height !== height) [c.canvas.width, c.canvas.height] = [width, height];
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, width, height);
    return c;
  };
  return { sheet, kept: (name) => layers.get(name)! };
}

/** The figure in one color on a clean canvas, once for each offset, px. */
export function silhouette(c: Ctx, figure: Ctx, color: string, offsets: readonly (readonly [number, number])[] = [[0, 0]]): Ctx {
  for (const [dx, dy] of offsets) c.drawImage(figure.canvas, dx, dy);
  c.globalCompositeOperation = 'source-in';
  c.fillStyle = color;
  c.fillRect(0, 0, c.canvas.width, c.canvas.height);
  c.globalCompositeOperation = 'source-over';
  return c;
}

export interface Box {
  left: number;
  top: number;
  width: number;
  height: number;
}
/** Where one px of the figure goes on the floor, to the right and up. */
export interface Laid {
  right: Pt;
  up: Pt;
}

/** Box of the shadow on the frame: the box of the figure laid on the floor from the point where it stands. */
export function laidFrame({ left, top, width, height }: Box, { x, y }: Pt, { right, up }: Laid): Box {
  const corners = [left - x, left + width - x].flatMap((dx) => [y - top, y - top - height].map((h) => ({ x: x + right.x * dx + up.x * h, y: y + right.y * dx + up.y * h })));
  const [xs, ys] = [corners.map((c) => c.x), corners.map((c) => c.y)];
  const [x0, y0] = [Math.floor(Math.min(...xs)), Math.floor(Math.min(...ys))];
  return { left: x0, top: y0, width: Math.ceil(Math.max(...xs)) - x0, height: Math.ceil(Math.max(...ys)) - y0 };
}

/** The silhouette laid on the floor by the light of the scene. */
export function paintLaid(target: Ctx, flat: Ctx, box: Box, { x, y }: Pt, laid: Laid) {
  const out = laidFrame(box, { x, y }, laid);
  target.setTransform(1, 0, 0, 1, 0, 0);
  target.clearRect(0, 0, out.width, out.height);
  target.setTransform(laid.right.x, laid.right.y, -laid.up.x, -laid.up.y, x - out.left, y - out.top);
  target.drawImage(flat.canvas, box.left - x, box.top - y);
}
