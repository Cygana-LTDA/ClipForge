/** What is on the support desk at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { checklist, drive, DRIVE, keyboard, laptop, mouse, mug, pen, plug } from '../objects/office.ts';
import { between, type Camera } from '../perspective/camera.ts';
import type { Solid } from '../perspective/solid.ts';
import type { DESK_VIEWS } from './manifest.ts';

export const TABLE = { box: { x: -760, y: -640, w: 1620, d: 1840 }, r: 34, h: 46, module: 216 } as const;

const SEEN_AT = { screen: { x: 540, y: 940 }, focal: 1700, target: { x: 12, y: 0 } } as const;
export const VIEWS: Record<(typeof DESK_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, distance: 2060, pitch: 46, yaw: 0 },
  left: { ...SEEN_AT, distance: 1920, pitch: 50, yaw: 13 },
  right: { ...SEEN_AT, distance: 1780, pitch: 46, yaw: -7 },
  screen: { ...SEEN_AT, target: { x: 4, y: -60 }, distance: 1770, pitch: 56, yaw: -3 },
};

export interface DeskCues {
  plug: number;
  files: number;
  test: number;
  done: number;
}

const LANDS = 12;
const CLICK = 9;

export function deskCamera(from: Camera, to: Camera, frame: number, frames: number): Camera {
  return between(from, to, interpolate(frame, [0, Math.max(1, frames - 1)], [0, 1], { easing: Easing.inOut(Easing.sine) }));
}

export function deskSolids(move: Pick<BrandMove, 'motion'>, frame: number, cues: DeskCues, label: { text: string; size: number }, accent: string): Solid[] {
  const acted = (at: number, frames: number) => (frame <= at ? 0 : interpolate(frame, [at, at + frames], [0, 1], { easing: cubicBezier(...move.motion.enterCurve) }));
  const done = frame >= cues.done;
  // It is already coming down on frame 0, so the scene starts with something happening.
  const down = interpolate(frame, [0, LANDS], [0, 1], { easing: (t) => t * t });
  const at = { x: -470, y: -70 };
  const port = { x: at.x + DRIVE.w, y: at.y + DRIVE.d / 2 };
  // The plug is in on its frame: it leaves before, as the hand of who does it.
  const away = 1 - acted(cues.plug - CLICK, CLICK);
  const tested = frame <= cues.test ? 0 : interpolate(frame, [cues.test, Math.max(cues.test + 1, cues.done)], [0, 1]);
  const files = frame < cues.files ? 0 : 1 + Math.floor((frame - cues.files) / 3);
  return [
    drive({ ...at, z: 110 * (1 - down), turn: -8 * (1 - acted(3, LANDS - 3)) }, { ...label, prop: '/label' }, tested, done, accent),
    plug(port, away, 14),
    laptop({ x: 14, y: -160 }, files === 0 ? { on: false } : { on: true, files, chosen: frame >= cues.test, opened: done }, accent),
    mug({ x: -430, y: -330 }),
    keyboard({ x: -344, y: 530 }, frame >= cues.test - 3 && frame < cues.test + 4),
    mouse({ x: 240, y: 550 }),
    checklist({ x: -240, y: 850 }, (away === 0 ? 1 : 0) + (tested > 0 ? 1 : 0) + (done ? 1 : 0), accent),
    pen({ x: 30, y: 870 }),
  ];
}
