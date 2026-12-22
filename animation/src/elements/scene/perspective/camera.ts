/**
 * Camera of a scene in perspective (pure): where a point of the world falls on the frame.
 *
 * The world is a table seen from above: X to the right, Y to the viewer, Z up from the top of the table, in px.
 * Everything is projected here and drawn as flat vectors. The 3D of the browser (`matrix3d`, `preserve-3d`) keeps
 * each plane at the resolution it was first painted at and decides alone what covers what, so the pixels of a
 * frame depended on the frames before it (docs/index.html#animacao-pacote).
 */
import type { Pt } from '../../diagram/path.ts';

export type V3 = readonly [number, number, number];

export interface Camera {
  /** Point of the table the camera looks at, and where it falls on the frame. */
  target: Pt;
  screen: Pt;
  /** From the eye to the target, px. What is at the target is drawn at `focal / distance` of its size. */
  distance: number;
  focal: number;
  /** Degrees: 0 looks straight down, 90 along the table. */
  pitch: number;
  /** Degrees around the target. */
  yaw: number;
}

const RAD = Math.PI / 180;
/** Closer than this to the eye a point has no place on the frame, px. */
const NEAR = 60;

/** Camera between two others. `t` already has the easing. */
export function between(a: Camera, b: Camera, t: number): Camera {
  const mix = (from: number, to: number) => from + (to - from) * t;
  const point = (from: Pt, to: Pt) => ({ x: mix(from.x, to.x), y: mix(from.y, to.y) });
  return {
    target: point(a.target, b.target),
    screen: point(a.screen, b.screen),
    distance: mix(a.distance, b.distance),
    focal: mix(a.focal, b.focal),
    pitch: mix(a.pitch, b.pitch),
    yaw: mix(a.yaw, b.yaw),
  };
}

/** Where the eye is, in the world. */
export function eye({ target, distance, pitch, yaw }: Camera): V3 {
  const back = distance * Math.sin(pitch * RAD);
  return [target.x + back * Math.sin(yaw * RAD), target.y + back * Math.cos(yaw * RAD), distance * Math.cos(pitch * RAD)];
}

/** Size on the frame of 1 px of the world at a point. */
export function scaleAt(camera: Camera, point: V3): number {
  return camera.focal / view(camera, point)[2];
}

/** Right, down and away from the eye. */
function view({ target, distance, pitch, yaw }: Camera, [px, py, z]: V3): V3 {
  const [x, y] = [px - target.x, py - target.y];
  const [cy, sy, cp, sp] = [Math.cos(yaw * RAD), Math.sin(yaw * RAD), Math.cos(pitch * RAD), Math.sin(pitch * RAD)];
  const [a, b] = [x * cy - y * sy, x * sy + y * cy];
  const depth = distance - b * sp - z * cp;
  if (depth < NEAR) throw new Error(`runtime.render_failed: ponto (${[px, py, z].map(Math.round).join(', ')}) atrás da câmera da cena em perspectiva`);
  return [a, b * cp - z * sp, depth];
}

export function project(camera: Camera, point: V3): Pt {
  const [x, y, depth] = view(camera, point);
  return { x: camera.screen.x + (x * camera.focal) / depth, y: camera.screen.y + (y * camera.focal) / depth };
}
