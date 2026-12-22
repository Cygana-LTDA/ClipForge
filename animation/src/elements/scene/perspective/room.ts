/**
 * A closed room that can be filmed from any side (pure): four walls, floor and ceiling. A wall with its back to the
 * camera is left out, with what hangs from it, as the open side of a stage.
 */
import type { Pt } from '../../diagram/path.ts';
import { ahead, facing, lying, swung, type Body, type Plane } from './body.ts';
import { eye, type Camera, type V3 } from './camera.ts';
import { rect, type Mark } from './marks.ts';
import type { Place } from './RoomStage.tsx';
import { mix, seen } from './solid.ts';

/** The walls by where they are; the back one is the farthest from a camera with yaw 0. */
export type WallName = 'back' | 'left' | 'right' | 'front';

export interface RoomSize {
  /** x and y of the walls, px of the room. */
  left: number;
  right: number;
  back: number;
  front: number;
  /** z of the floor and of the ceiling; 0 is the height the cameras look at. */
  floor: number;
  ceiling: number;
}

/** Each wall with px of its own: from its left corner, seen from inside, and down from z 0. */
export function wallPlane({ left, right, back, front }: RoomSize, wall: WallName): Plane {
  if (wall === 'back') return facing([left, back, 0]);
  if (wall === 'left') return swung(facing([left, front, 0]), -90);
  if (wall === 'right') return swung(facing([right, back, 0]), 90);
  return swung(facing([right, front, 0]), 180);
}
export const wallWidth = ({ left, right, back, front }: RoomSize, wall: WallName) => (wall === 'back' || wall === 'front' ? right - left : front - back);

/** Colors of a room. Each brand gives its own; the shape of the room and of its furniture stays. */
export interface RoomLook {
  wall: string;
  floor: string;
  ceiling: string;
  /** Line along the top of the skirting board and of the ceiling. */
  trim: string;
  shadow: string;
}

const SKIRT = 54;
/** How much darker each wall is: the window is on the left one, so the right one takes the light. */
const SHADE: Record<WallName, number> = { back: 0, right: -0.05, left: 0.16, front: 0.1 };
const toned = (color: string, by: number) => mix(color, by < 0 ? '#FFFFFF' : '#000000', Math.abs(by));

export interface Decor {
  walls?: Partial<Record<WallName, readonly Mark[]>>;
  floor?: readonly Mark[];
  ceiling?: readonly Mark[];
}

/** px of the floor and of the ceiling go from the back left corner; from the left and to the front. */
export function roomPlaces(size: RoomSize, look: RoomLook, decor: Decor, camera: Camera): Place[] {
  const { left, right, back, front, floor, ceiling } = size;
  const from = eye(camera);
  const [w, d] = [right - left, front - back];
  const area = (x0: number, y0: number, x1: number, y1: number): Pt[] => [{ x: x0, y: y0 }, { x: x1, y: y0 }, { x: x1, y: y1 }, { x: x0, y: y1 }];
  const walls = (['back', 'left', 'right', 'front'] as const).map((name): Place => {
    const color = toned(look.wall, SHADE[name]);
    const long = wallWidth(size, name);
    return {
      plane: wallPlane(size, name),
      area: area(0, -ceiling, long, -floor),
      fill: color,
      shadow: mix(color, look.shadow, 0.7),
      marks: [...(decor.walls?.[name] ?? []), rect(0, -floor - SKIRT, long, SKIRT, mix(color, '#000000', 0.45)), rect(0, -floor - SKIRT - 5, long, 5, look.trim), rect(0, -ceiling, long, 26, mix(color, '#000000', 0.35))],
    };
  });
  const flat: Place[] = [
    { plane: { o: [left, back, ceiling], u: [1, 0, 0], v: [0, 1, 0], n: [0, 0, -1] }, area: area(0, 0, w, d), fill: look.ceiling, shadow: look.ceiling, marks: decor.ceiling ?? [], casts: () => false },
    { plane: lying([left, back, floor]), area: area(0, 0, w, d), fill: look.floor, shadow: mix(look.floor, look.shadow, 0.62), marks: decor.floor ?? [] },
  ];
  return [...flat, ...walls].filter(({ plane }) => seen(from, plane.o, plane.n));
}

/** A piece of the room, and the wall it hangs from or leans on. */
export interface Furnished {
  body: Body;
  wall?: WallName;
}

/** Closer than this to the eye a piece is out of the shot: it would be beside or behind the camera, px. */
const NEAR = 170;

/** What the camera sees: without the pieces of the walls that are out, and without the ones the camera is inside of. */
export function inShot(size: RoomSize, pieces: readonly Furnished[], camera: Camera): Body[] {
  const from = eye(camera);
  const out = (wall: WallName) => !seen(from, wallPlane(size, wall).o, wallPlane(size, wall).n);
  return pieces.filter(({ body, wall }) => !(wall && out(wall)) && body.hulls.every(({ points }) => points.every((p: V3) => ahead(camera, p) > NEAR))).map(({ body }) => body);
}
