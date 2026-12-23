/** The part of a flat shape that is in front of the camera (pure): a floor seen in diagonal has corners behind the eye. */
import type { Pt } from '../../diagram/path.ts';
import { eye, type Camera } from './camera.ts';
import { cut } from './clip.ts';

/** Nearer than this a shape leaves the frame by far, px. */
const NEAR = 200;

/** A shape that is all ahead comes back with the same points. */
export function ahead(camera: Camera, points: readonly Pt[], z: number): readonly Pt[] {
  const [ex, ey, ez] = eye(camera);
  // Away from the eye, along the line to the target.
  const way = { x: (camera.target.x - ex) / camera.distance, y: (camera.target.y - ey) / camera.distance, z: -ez / camera.distance };
  const depth = (p: Pt) => (p.x - ex) * way.x + (p.y - ey) * way.y + (z - ez) * way.z - NEAR;
  return points.every((p) => depth(p) >= 0) ? points : cut(points, depth, 'crossing');
}
