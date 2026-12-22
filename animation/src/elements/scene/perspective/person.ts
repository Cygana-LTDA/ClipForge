/**
 * Place of a character in a scene in perspective (pure): a flat layer that always faces the camera, standing on a point.
 *
 * What keeps it from looking like cardboard: the feet stay on their point of the table while the camera moves, the size
 * is the one of that point, objects pass in front of it and behind it, and its shadow is the one of its silhouette
 * under the light of the scene, so it turns with the table.
 */
import type { Staged } from '../../character/client/place.ts';
import type { Pt } from '../../diagram/path.ts';
import { project, scaleAt, type Camera, type V3 } from './camera.ts';
import { roundedRect } from './marks.ts';
import { SHADOW, type Solid } from './solid.ts';

export interface Person {
  /** Id of the layer of the character, in the same scene. */
  layer: string;
  /** Point between the feet, px of the world. */
  x: number;
  y: number;
  /** What the feet are on: 0 is the top of the table, more is the top of something on it. */
  z?: number;
  /** Height of the tallest character, px of the world; the others keep their size beside it. */
  height: number;
  /** The most a figure may take from its feet to the top of its head, px of the world: a taller one gets smaller instead of covering what is above. */
  room?: number;
  /** Point of the world the front hand goes to, and how much of the way it has gone (0 to 1). */
  reach?: { at: V3; amount: number };
  /** Where it faces, looks and steps, when the scene moves it (`walk.ts`). */
  staged?: Staged;
}

export interface Standing {
  /** Feet on the frame, and px of the frame per px of the world there. */
  feet: Pt;
  scale: number;
  /** Where one px of the frame goes in the shadow: to the right and up the figure, both from the feet. */
  shadow: { right: Pt; up: Pt };
}

/**
 * Caption of a scene with a person, beside the waist (`text.caption`, props `y` and `size`). It is inside the area of an
 * organic post, not inside AD_FREE_AREA, which ends at y 1248 (src/lint/math.ts).
 */
export const CAPTION_AT_WAIST = { y: 1400, size: 46 } as const;

const RAD = Math.PI / 180;

export function standing(camera: Camera, { x, y, z = 0 }: Person): Standing {
  const at = (px: number, py: number) => project(camera, [px, py, z]);
  const feet = at(x, y);
  const scale = scaleAt(camera, [x, y, z]);
  // The figure is as wide as the frame sees it: its right is the right of the camera, laid on the floor.
  const [cos, sin] = [Math.cos(camera.yaw * RAD), Math.sin(camera.yaw * RAD)];
  const from = (dx: number, dy: number): Pt => {
    const [a, b] = [at(x - dx, y - dy), at(x + dx, y + dy)];
    return { x: (b.x - a.x) / 2 / scale, y: (b.y - a.y) / 2 / scale };
  };
  return { feet, scale, shadow: { right: from(cos, -sin), up: from(SHADOW.x, SHADOW.y) } };
}

/** Width by the height, and thickness: what the flat figure takes of the scene, to find what is in front of it and behind. */
const FLAT = { w: 0.56, d: 8 } as const;

/** The figure as a thin prism turned to the camera. An object that touches it fails the frame, as two objects do. */
export function footprint({ yaw }: Camera, { layer, x, y, z = 0, height }: Person): Solid {
  if (z < 0) throw new Error('runtime.render_failed: o personagem da cena em perspectiva fica sobre o tampo (z de 0 para cima)');
  const w = height * FLAT.w;
  const box = { x: -w / 2, y: -FLAT.d / 2, w, d: FLAT.d };
  const none = '#000000';
  return { id: `personagem ${layer}`, x, y, z, turn: -yaw, parts: [{ outline: roundedRect({ x: box.x, y: box.y, w: box.w, h: box.d }), box, z: 0, h: height, tones: { top: none, light: none, mid: none, dark: none } }] };
}
