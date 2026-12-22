/** What is on the meeting table at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { ARMS, board, folder, FOLDER_TOP, networkSwitch, redStone, tableLeaf, type Arm } from '../objects/meeting.ts';
import { laptop } from '../objects/office.ts';
import { cooler } from '../objects/repair.ts';
import { browser, leaning, phone, WINDOW, HANDSET, type Lit } from '../objects/studio.ts';
import { lying, type Body, type Light } from '../perspective/body.ts';
import type { Camera } from '../perspective/camera.ts';
import { carried, sized } from '../perspective/carry.ts';
import { times, type Mark } from '../perspective/marks.ts';
import type { Place } from '../perspective/RoomStage.tsx';
import { mix } from '../perspective/solid.ts';
import type { MEETING_VIEWS } from './manifest.ts';

const SEEN_AT = { target: { x: 0, y: 0 }, screen: { x: 540, y: 975 }, focal: 1900, pitch: 33 } as const;
export const VIEWS: Record<(typeof MEETING_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, distance: 2460, yaw: 0 },
  left: { ...SEEN_AT, distance: 2440, yaw: 7 },
  right: { ...SEEN_AT, distance: 2360, yaw: -6 },
  near: { ...SEEN_AT, distance: 2330, pitch: 36, yaw: 0 },
};

/** With a character the table goes up and away, so the floor in front of it is free. */
export const beside = (camera: Camera): Camera => ({ ...camera, screen: { x: 560, y: 850 }, distance: camera.distance * 0.3 + 1950, yaw: camera.yaw * 0.5 });

export const FLOOR = -70;
/** Feet and height of a character: on the floor, in front of the left corner, seen with `beside`; the caption is at the right, at the waist. */
export const PERSON = { x: -330, y: 1160, z: FLOOR, height: 600 } as const;

/** Light from above, a little from the back left. */
export const LIGHT: Light = [0.42, 0.3, -1];

export interface MeetingCues {
  /** Frame in which each leaf is open. */
  open: readonly number[];
  gather: number;
  case: number;
  owner: number;
  start: number;
  end: number;
}

type Move = Pick<BrandMove, 'motion'>;

const progress = (frame: number, from: number, frames: number) => interpolate(frame, [from, from + Math.max(1, frames)], [0, 1]);
const smooth = Easing.inOut(Easing.sine);

/** The leaf turns before its word and is flat right after it; its object comes over the open leaf. */
const TURN = { before: 9, frames: 13 } as const;
const COMES = { after: 2, frames: 13, from: 640, height: 80 } as const;
/** How far each object goes to the middle, on each axis. */
const GATHERS = { x: 56, back: 48, front: 12, frames: 16 } as const;
/** Frames the folder and the stone take from the border to their place: they are down on their word. */
const LANDS = 18;

export const leafDegrees = (frame: number, at: number) => 180 * smooth(progress(frame, at - TURN.before, TURN.frames));

/** Where an object is, from its place: it comes from the side of its arm, above the table. */
function arrival(move: Move, frame: number, at: number, { sx, sy }: Arm, gather: number) {
  const t = progress(frame, at + COMES.after, COMES.frames);
  if (t === 0) return null;
  const near = cubicBezier(...move.motion.enterCurve)(t);
  const joined = smooth(progress(frame, gather - 3, GATHERS.frames));
  return { x: sx * (COMES.from * (1 - near) - GATHERS.x * joined), y: sy > 0 ? 110 * (1 - near) - GATHERS.front * joined : GATHERS.back * joined, z: COMES.height * (1 - t) ** 2 };
}

/** A lamp over everything: the screens are always ready here. */
const DAY: Lit = { lamp: { at: [0, 4000, 4000], to: [0, 0, 0], half: 60 }, light: LIGHT };
const SCREEN = { scale: 0.39, x: 236, y: -462 } as const;
const PHONE = { scale: 0.5, x: 498, y: -352 } as const;

function objectOf(arm: Arm, by: { x: number; y: number; z: number }, frame: number, camera: Camera, accent: string, turned: number): Body {
  const { x, y, z } = by;
  if (arm.id === 'pixel') return carried((at) => laptop(at, { on: true, files: 6, chosen: true, opened: false }, accent), { x: x - 574, y: y - 548, z, scale: 0.62 }, camera);
  if (arm.id === 'atomx') return networkSwitch({ x: x - 546, y: y + 392, z, scale: 0.68 }, frame, accent);
  if (arm.id === 'shiva') return carried((at, near) => cooler(at, near, turned, accent), { x: x + 206, y: y + 424, z, scale: 0.52 }, camera);
  const screen = (what: typeof WINDOW | typeof HANDSET, { scale, x: left, y: front }: { scale: number; x: number; y: number }, lean: number, swing: number) => sized(leaning([x + left, y + front, z], what.h * scale, lean, swing), scale);
  const page = browser(screen(WINDOW, SCREEN, 20, -4), z, DAY, 99, 'rest', accent)[1];
  const small = phone(screen(HANDSET, PHONE, 26, -8), z, DAY, 99, false, accent)[1];
  return { id: 'telas', hulls: [...page.hulls, ...small.hulls], paint: [...page.paint, ...small.paint] };
}

const CASE = { x: 0, y: 40 } as const;
/** On the cover, right of the name. */
const OWNER = { x: 164, y: 98 } as const;

export interface Table {
  frame: number;
  cues: MeetingCues;
  /** Name on the folder, and the one it takes when the last item is ticked. */
  label: { text: string; done: string; size: number };
  accent: string;
}

export function meetingBodies(move: Move, camera: Camera, { frame, cues, label, accent }: Table): Body[] {
  // The fan starts when it lands and does not stop.
  const turned = Math.max(0, frame - cues.open[3]) * 21;
  const objects = ARMS.flatMap((arm, i) => {
    const by = arrival(move, frame, cues.open[i], arm, cues.gather);
    return by ? [objectOf(arm, by, frame, camera, accent, turned)] : [];
  });

  // From the border, over the objects: 1 is outside, 0 is down.
  const away = (at: number) => 1 - cubicBezier(0.3, 0, 0.3, 1)(progress(frame, at - LANDS, LANDS));
  const lift = (flies: number) => 260 * Math.sin(Math.PI * flies ** 0.8);
  const flies = away(cues.owner);
  const owner = flies === 1 ? [] : [redStone([OWNER.x + 760 * flies, OWNER.y + 90 * flies, FOLDER_TOP + lift(flies)], 270 * flies, accent)];

  // It comes by the right, off the place of a character.
  const slides = away(cues.case);
  const out = cubicBezier(...move.motion.enterCurve)(progress(frame, cues.start - 6, 14));
  const step = Math.max(1, (cues.end - cues.start) / 3);
  const done = frame < cues.start ? 0 : Math.min(4, 1 + Math.floor((frame - cues.start) / step));
  const held = slides === 1 ? [] : [folder([CASE.x + 420 * slides, CASE.y + 1500 * slides, lift(slides)], -3 - 16 * slides, out, done, { size: label.size, ...(done === 4 ? { text: label.done, prop: '/doneLabel' } : { text: label.text, prop: '/label' }) }, accent, LIGHT, owner)];

  const degrees = cues.open.map((at) => leafDegrees(frame, at));
  const over = [...objects, ...held, ...owner];
  // A leaf throws its shadow while it is up; the drawing of its own faces does not matter for it.
  const turning = (skip: number) => ARMS.flatMap((arm, i) => (i !== skip && degrees[i] > 0 && degrees[i] < 180 ? [tableLeaf(arm, degrees[i], accent, LIGHT, [])] : []));
  const lit = progress(frame, cues.owner, 26) * 4;
  return [board(lit, accent, LIGHT, [...over, ...turning(-1)]), ...ARMS.map((arm, i) => tableLeaf(arm, degrees[i], accent, LIGHT, [...over, ...turning(i)])), ...over];
}

/** Dark floor with seams in diagonal, as the sides of the table. */
export function meetingFloor(ground: string): Place[] {
  const [far, step] = [3000, 420];
  const fill = mix(ground, '#FFFFFF', 0.045);
  const seam = mix(ground, '#FFFFFF', 0.1);
  const half = 3;
  const seams = times(13, (i): Mark[] => {
    const at = (i - 6) * step;
    const band = (sign: 1 | -1): Mark => ({ kind: 'area', points: [[at - far, -far * sign], [at + far, far * sign], [at + far + half * 2, far * sign], [at - far + half * 2, -far * sign]].map(([x, y]) => ({ x, y })), fill: seam });
    return [band(1), band(-1)];
  }).flat();
  return [{ plane: lying([0, 0, FLOOR]), area: [[-far, -far], [far, -far], [far, far], [-far, far]].map(([x, y]) => ({ x, y })), fill, shadow: '#030303', marks: seams }];
}
