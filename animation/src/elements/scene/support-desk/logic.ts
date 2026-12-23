/** What is on the support desk at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { checklist, drive, DRIVE, WIDE_LABEL, keyboard, laptop, mouse, mug, pen, plug } from '../objects/office.ts';
import { between, type Camera, type V3 } from '../perspective/camera.ts';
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

/** With a person the camera turns less and looks nearer to it: the nearer a point is, the more a turn moves it. */
const SEEN_WITH_PERSON = { screen: { x: 540, y: 1040 }, focal: 1700, target: { x: 12, y: 160 } } as const;
export const VIEWS_WITH_PERSON: Record<(typeof DESK_VIEWS)[number], Camera> = {
  wide: { ...SEEN_WITH_PERSON, distance: 1980, pitch: 47, yaw: 0 },
  left: { ...SEEN_WITH_PERSON, distance: 1900, pitch: 47, yaw: 6 },
  right: { ...SEEN_WITH_PERSON, distance: 1730, pitch: 45, yaw: -4 },
  screen: { ...SEEN_WITH_PERSON, distance: 1830, pitch: 49, yaw: -2 },
};
/** v3: the camera turns a little less, so the widest character is whole at the start and its hand is off the caption at the end. */
export const VIEWS_V3: typeof VIEWS_WITH_PERSON = {
  ...VIEWS_WITH_PERSON,
  left: { ...VIEWS_WITH_PERSON.left, yaw: 4 },
  right: { ...VIEWS_WITH_PERSON.right, distance: 1800, yaw: -3 },
};
/** Feet and height on the desk: below the drive, left of the caption. */
export const PERSON = { x: -190, y: 915, height: 760 } as const;

/** Frames the hand takes to get to the plug, how long it stays there and the way back. */
const HAND = { go: 9, stay: 8, back: 10 } as const;
const smooth = { easing: Easing.inOut(Easing.sine) };

/** The hand of the person takes the plug to the drive; later it shows the screen, from the files until the file opens. */
export function personReach(move: Pick<BrandMove, 'motion'>, frame: number, cues: DeskCues): { at: V3; amount: number } {
  const start = cues.plug - CLICK - HAND.go;
  const leaves = cues.plug + HAND.stay;
  // One thing at a time: the hand is back before it goes to the screen.
  const shows = Math.max(cues.files - HAND.go, leaves + HAND.back);
  if (frame < shows) {
    const x = DRIVE_AT.x + DRIVE.w + 60 + PLUG_GAP * plugAway(move, frame, cues.plug);
    return { at: [x, DRIVE_AT.y + DRIVE.d / 2 + 24, 24], amount: interpolate(frame, [start, start + HAND.go, leaves, leaves + HAND.back], [0, 1, 1, 0], smooth) };
  }
  const opens = Math.max(shows + HAND.go + 1, cues.done - 4);
  return { at: [LAPTOP_AT.x + 150, LAPTOP_AT.y, 150], amount: interpolate(frame, [shows, shows + HAND.go, opens, opens + HAND.back], [0, 1, 1, 0], smooth) };
}

/** In an ad the camera is farther and looks at the drive and the notebook together: the two are whole inside AD_FREE_AREA. */
const SEEN_IN_AD = { screen: { x: 450, y: 930 }, focal: 1700, target: { x: 5, y: 60 } } as const;
export const VIEWS_AD: typeof VIEWS_WITH_PERSON = {
  wide: { ...SEEN_IN_AD, distance: 2660, pitch: 48, yaw: 0 },
  left: { ...SEEN_IN_AD, distance: 2660, pitch: 48, yaw: 3 },
  right: { ...SEEN_IN_AD, distance: 2640, pitch: 47, yaw: -2 },
  screen: { ...SEEN_IN_AD, distance: 2640, pitch: 49, yaw: -1 },
};

const V3 = { views: VIEWS_V3, notes: 670, person: { ...PERSON, x: -180, room: 530 }, table: TABLE, panel: DRIVE.label } as const;
/** By version of the scene: the cameras with a person, its place, the top of the notepad beside it, the table and the label of the drive. */
export const BESIDE_PERSON = {
  2: { ...V3, views: VIEWS_WITH_PERSON, notes: 560, person: PERSON },
  // The head of a tall character stays below the label of the drive.
  3: V3,
  4: { ...V3, panel: WIDE_LABEL },
  // Seen from farther, the table would end inside the frame.
  ad: { ...V3, views: VIEWS_AD, table: { ...TABLE, box: { x: -1000, y: -640, w: 2100, d: 2300 } }, panel: WIDE_LABEL },
} as const;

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

const DRIVE_AT = { x: -470, y: -70 } as const;
const LAPTOP_AT = { x: 14, y: -160 } as const;
const PLUG_GAP = 50;

const eased = (move: Pick<BrandMove, 'motion'>, frame: number, at: number, frames: number) =>
  frame <= at ? 0 : interpolate(frame, [at, at + frames], [0, 1], { easing: cubicBezier(...move.motion.enterCurve) });
/** The plug is in on its frame: it leaves before, as the hand of who does it. */
const plugAway = (move: Pick<BrandMove, 'motion'>, frame: number, plugAt: number) => 1 - eased(move, frame, plugAt - CLICK, CLICK);

export function deskSolids(move: Pick<BrandMove, 'motion'>, frame: number, cues: DeskCues, label: { text: string; size: number }, accent: string, person = false, notes: number = V3.notes, panel: typeof DRIVE.label | typeof WIDE_LABEL = DRIVE.label): Solid[] {
  const done = frame >= cues.done;
  // It is already coming down on frame 0, so the scene starts with something happening.
  const down = interpolate(frame, [0, LANDS], [0, 1], { easing: (t) => t * t });
  const at = DRIVE_AT;
  const port = { x: at.x + DRIVE.w, y: at.y + DRIVE.d / 2 };
  const away = plugAway(move, frame, cues.plug);
  const tested = frame <= cues.test ? 0 : interpolate(frame, [cues.test, Math.max(cues.test + 1, cues.done)], [0, 1]);
  const files = frame < cues.files ? 0 : 1 + Math.floor((frame - cues.files) / 3);
  const checked = (away === 0 ? 1 : 0) + (tested > 0 ? 1 : 0) + (done ? 1 : 0);
  return [
    drive({ ...at, z: 110 * (1 - down), turn: -8 * (1 - eased(move, frame, 3, LANDS - 3)) }, { ...label, prop: '/label' }, tested, done, accent, panel),
    plug(port, away, 14),
    laptop(LAPTOP_AT, files === 0 ? { on: false } : { on: true, files, chosen: frame >= cues.test, opened: done }, accent),
    ...(person ? [mug({ x: -340, y: 960, turn: 160 }), checklist({ x: 130, y: notes }, checked, accent), pen({ x: 84, y: notes + 30 })] : [
    mug({ x: -430, y: -330 }),
    keyboard({ x: -344, y: 530 }, frame >= cues.test - 3 && frame < cues.test + 4),
    mouse({ x: 240, y: 550 }),
    checklist({ x: -240, y: 850 }, checked, accent),
    pen({ x: 30, y: 870 })]),
  ];
}
