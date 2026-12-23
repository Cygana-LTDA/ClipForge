/** What is in the light studio at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { Pt } from '../../diagram/path.ts';
import { browser, DRAG, cursor, leaning, NOTE, note, PAD, pad, phone, sheet, SHEET, WINDOW, type ButtonState } from '../objects/studio.ts';
import { facing, lying, moved, on, shadowMarks, swung, type Body, type Light, type Plane } from '../perspective/body.ts';
import type { Camera, V3 } from '../perspective/camera.ts';
import { between, sized } from '../perspective/carry.ts';
import { circle, rect, times } from '../perspective/marks.ts';
import type { Place } from '../perspective/RoomStage.tsx';
import { mix } from '../perspective/solid.ts';
import { isLit, within, type Lamp } from '../perspective/spotlight.ts';
import type { STUDIO_VIEWS } from './manifest.ts';

export const FLOOR = -480;
/** Top left corners of the window and of the phone: both stand, a little turned to each other. */
export const WINDOW_AT: Plane = swung(facing([-520, 130, 340]), -16);
export const PHONE_AT: Plane = swung(facing([336, 130, 160]), 18);
export const SHEET_AT: Plane = leaning([-350, 930, FLOOR], SHEET.h, 22, 16);

const SEEN_AT = { screen: { x: 540, y: 862 }, focal: 1900, target: { x: 0, y: 0 } } as const;
export const VIEWS: Record<(typeof STUDIO_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, distance: 2560, pitch: 80, yaw: 0 },
  near: { ...SEEN_AT, distance: 2230, pitch: 82, yaw: -1 },
  left: { ...SEEN_AT, distance: 2560, pitch: 80, yaw: -9 },
  right: { ...SEEN_AT, distance: 2440, pitch: 81, yaw: 4 },
};

/** With a character everything goes up, so it floats over the caption and off the button. */
export const beside = (camera: Camera): Camera => ({ ...camera, screen: { x: 540, y: 772 }, distance: camera.distance * 0.4 + 1560, yaw: camera.yaw * 0.6 });
/** Point of the floor below a character, and its height: in front of the window, on the left, between the screens and the caption. */
export const PERSON = { x: -190, y: 590, z: FLOOR, height: 400 } as const;

/** What changes place with a character: the sheet goes below the caption, there is a pad of notes on the floor, and more of the floor is lit. */
export interface Layout {
  sheet: Plane;
  pad?: Plane;
  lit: number;
}
const PERSON_SHEET = sized(leaning([-30, 1345, FLOOR], SHEET.h * 0.8, 70, 10), 0.8);
export const LAYOUTS: { alone: Layout; person: Layout; personV3: Layout } = {
  alone: { sheet: SHEET_AT, lit: 640 },
  person: { sheet: PERSON_SHEET, pad: leaning([214, 420, FLOOR], NOTE.h, 24, 14), lit: 960 },
  // Nearer to the character: the word of the note is never under the buttons of the apps.
  personV3: { sheet: PERSON_SHEET, pad: leaning([130, 420, FLOOR], NOTE.h, 24, 14), lit: 960 },
};

const LAMP: V3 = [-300, 2400, 760];
/** Where the light looks at and how open it is: a small circle that goes over the window and back, the whole window, everything on the stage. */
const LIGHTS = {
  small: { path: [[-360, 0, 150], [95, 0, 70], [-330, 0, -95]], half: 3.4 },
  window: { to: [-124, 0, 48], half: 13.7 },
  stage: { to: [-40, 200, -140], half: 30 },
} as const;
/** The circle on the floor opens with the light: first around the foot of the window, then around all of the stage. */
const CIRCLE = { x: -20, y: [90, 370], r: 330 } as const;
/** The way of the shadows, on the floor and on the face of a screen. */
export const ON_FLOOR: Light = [0.3, -0.6, -1];
const ON_FACE: Light = [0.35, -1, -0.6];

export interface StudioCues {
  draw: number;
  ready: number;
  phone: number;
  click: number;
  note: number;
}

type Move = Pick<BrandMove, 'motion'>;

const point = (a: V3, b: V3, t: number): V3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const progress = (frame: number, from: number, frames: number) => interpolate(frame, [from, from + frames], [0, 1]);
/** Frames before its word that the light starts to open: it is felt on the word. */
const EARLY = 4;

/** The light opens twice, by the gesture of the brand: how much of each opening is done. */
function openings({ motion }: Move, frame: number, cues: StudioCues) {
  const done = (at: number) => cubicBezier(...motion.enterCurve)(progress(frame, at - EARLY, motion.enterFrames));
  return { opens: done(cues.ready), spreads: done(Math.max(cues.phone, cues.ready + motion.enterFrames)) };
}

/** The light on the screens. It crosses the window from frame 0, comes back while the plan is drawn, and opens. */
export function lampAt(move: Move, frame: number, cues: StudioCues): Lamp {
  const { small, window, stage } = LIGHTS;
  const { opens, spreads } = openings(move, frame, cues);
  const turn = Math.max(1, Math.min(cues.draw - 8, cues.ready - EARLY - 1));
  const goes = Easing.out(Easing.sine)(progress(frame, 0, turn));
  const returns = Easing.inOut(Easing.sine)(progress(frame, turn, Math.max(1, cues.ready - turn)));
  const small3 = point(point(small.path[0], small.path[1], goes), small.path[2], returns);
  const to = point(point(small3, window.to, opens), stage.to, spreads);
  return { at: LAMP, to, half: small.half + (window.half - small.half) * opens + (stage.half - window.half) * spreads };
}

const PRESS = { go: 18, down: 3, hold: 5, up: 6 } as const;
/** Where the cursor waits, what it presses, and what it looks for before the note, px of the window. */
const START: Pt = { x: 250, y: 500 };
const REST: Pt = { x: 640, y: 440 };
const AIM: Pt = { x: WINDOW.button.x + 150, y: WINDOW.button.y + 34 };
const BESIDE: Pt = { x: AIM.x + 74, y: AIM.y + 26 };
const SEEK: Pt = { x: 610, y: 262 };
const ASIDE: Pt = { x: 470, y: 440 };
const STUCK: Pt = { x: 556, y: 206 };
const LANDS = 9;
/** The phone shows the same answer this long after the window. */
const FOLLOWS = 14;
/** Frames before the note: the cursor leaves the button, gets to the picture, leaves it, and is out of the way. */
const SEARCH = [46, 28, 21, LANDS + 1] as const;

/** Tip of the cursor. It drags the frame of the picture open in the plan. It never stops: where it waits, it floats. */
export function cursorAt(frame: number, { draw, click, note: noteAt }: StudioCues): Pt {
  const smooth = Easing.inOut(Easing.sine);
  const free = click + PRESS.hold + PRESS.up / 2;
  const { x, y, w, h } = WINDOW.image;
  const drags = draw + DRAG + 14 <= click - PRESS.go;
  const drawing: [number, Pt][] = drags ? [[0, START], [draw, { x, y }], [draw + DRAG, { x: x + w, y: y + h }], [draw + DRAG + 14, REST]] : [];
  const stops: [number, Pt][] = [...drawing, [click - PRESS.go, REST], [click - PRESS.down, AIM], [free, AIM], [free + 16, BESIDE]];
  // Without time to look for something, it stays by the button.
  if (noteAt - SEARCH[0] >= free + 16) stops.push(...SEARCH.map((before, i): [number, Pt] => [noteAt - before, [BESIDE, SEEK, SEEK, ASIDE][i]]));
  const next = stops.findIndex(([at]) => at > frame);
  const [from, to] = next === 0 ? [stops[0], stops[0]] : next < 0 ? [stops[stops.length - 1], stops[stops.length - 1]] : [stops[next - 1], stops[next]];
  const t = from === to ? 0 : smooth((frame - from[0]) / (to[0] - from[0]));
  const loose = 1 - smooth(progress(frame, click - PRESS.go, PRESS.go - PRESS.down)) + smooth(progress(frame, free, 16));
  const held = drags ? smooth(progress(frame, draw - 14, 14)) - smooth(progress(frame, draw + DRAG, 14)) : 0;
  return { x: from[1].x + (to[1].x - from[1].x) * t, y: from[1].y + (to[1].y - from[1].y) * t + Math.sin(frame / 13) * 9 * loose * (1 - held) };
}

export function studioBodies(move: Move, frame: number, cues: StudioCues, label: { text: string; size: number }, colors: { accent: string; note: string }, layout: Layout = LAYOUTS.alone): Body[] {
  const front = moved(WINDOW_AT, { x: 0, y: 0 }, WINDOW.d);
  const released = cues.click + PRESS.hold;
  const presses = interpolate(frame, [cues.click - PRESS.down, cues.click, released, released + PRESS.up], [0, 1, 1, 0], { easing: Easing.inOut(Easing.sine) });
  const arrow = cursor(front, cursorAt(frame, cues), 54 - 46 * presses);
  const state: ButtonState = frame < cues.click ? 'rest' : frame < released ? 'down' : 'done';

  // The note comes from in front of the window and sticks on its word.
  const far = 1 - cubicBezier(...move.motion.enterCurve)(progress(frame, cues.note - LANDS, LANDS + 1));
  const flying = frame <= cues.note - LANDS ? [] : [note(front, { x: STUCK.x - 110 * far, y: STUCK.y - 50 * far }, 1 + 260 * far, -5 - 14 * far, { ...label, prop: '/label' }, colors.note)];
  const light = { lamp: lampAt(move, frame, cues), light: ON_FACE };
  // With a character, its hand takes the note from the pad.
  // In the dark there is only the pad: the note is seen, and read, when the light gets there.
  const paper = layout.pad ? (isLit(light.lamp, layout.pad, NOTE.w, NOTE.h) || frame > cues.note + HAND.takes ? [note(notePlane(frame, cues, layout.pad), { x: 0, y: 0 }, 0, 0, { ...label, prop: '/label' }, colors.note)] : []) : flying;
  const pads = layout.pad ? [pad(layout.pad, light, colors.note)] : [];
  return [...browser(WINDOW_AT, FLOOR, { ...light, over: [arrow, ...paper] }, frame - cues.draw, state, colors.accent), arrow, ...paper, ...phone(PHONE_AT, FLOOR, light, frame - cues.draw, frame >= released + FOLLOWS, colors.accent), ...pads, sheet(layout.sheet, light, colors.accent)];
}

/** Frames around the word of the note: the hand leaves for the pad, is on it, takes the note, holds it on the window, and is back. */
const HAND = { goes: -26, there: -16, takes: -14, holds: 9, back: 23 } as const;
/** Where the finger is on the note: its lower left corner, off the word. */
const FINGER: Pt = { x: 40, y: NOTE.h - 26 };

/** The note on the pad, on its way to the window, and stuck to it on its word. */
export function notePlane(frame: number, { note: at }: StudioCues, from: Plane): Plane {
  const [start, end] = [moved(from, { x: 0, y: 0 }, PAD.d + 1), moved(moved(WINDOW_AT, { x: 0, y: 0 }, WINDOW.d), STUCK, 1, -5)];
  const t = Easing.inOut(Easing.sine)(progress(frame, at + HAND.takes, -HAND.takes));
  // Off the pad at once and far from the screens until the end: the phone is on the way.
  return moved(between(start, end, t), { x: 0, y: 0 }, 170 * Math.sin(Math.PI * t) ** 0.6);
}

/** The hand of the character goes to the pad, takes the note to the window and holds it there for a moment. */
export function personReach(frame: number, cues: StudioCues, from: Plane): { at: V3; amount: number } {
  const amount = interpolate(frame, [HAND.goes, HAND.there, HAND.holds, HAND.back].map((by) => cues.note + by), [0, 1, 1, 0], { easing: Easing.inOut(Easing.sine) });
  return { at: on(notePlane(frame, cues, from), FINGER, NOTE.d), amount };
}

const HALF = 2400;
const [BACK, FRONT] = [-1100, 1500];
const TILE = 300;

/** The window is between these and the floor: their shadow falls on it. */
const ON_WINDOW = ['cursor', 'recado'];

/** The tone of a shadow on the floor. */
export const unlitFloor = (ground: string) => mix(ground, '#FFFFFF', 0.05);

/** The floor of the stage: almost black, and light where the circle is. A shadow is as dark as a floor without light. */
export function studioFloor(move: Move, frame: number, cues: StudioCues, bodies: readonly Body[], colors: { ground: string; lit: string; seam: string }, { lit: wide }: Layout = LAYOUTS.alone): Place[] {
  const { ground, lit, seam } = colors;
  const plane = lying([0, 0, FLOOR]);
  const floor = mix(ground, '#FFFFFF', 0.1);
  const area = [[-HALF, BACK], [HALF, BACK], [HALF, FRONT], [-HALF, FRONT]].map(([x, y]) => ({ x, y }));
  const seams = (color: string) => [...times((HALF * 2) / TILE + 1, (i) => rect(-HALF + i * TILE, BACK, 7, FRONT - BACK, color)), ...times(9, (i) => rect(-HALF, BACK + i * TILE, HALF * 2, 7, color))];
  const { opens, spreads } = openings(move, frame, cues);
  const pool = circle(CIRCLE.x, CIRCLE.y[0] + (CIRCLE.y[1] - CIRCLE.y[0]) * spreads, CIRCLE.r * opens + (wide - CIRCLE.r) * spreads, 120);
  const light = within(opens > 0 ? pool : [], [{ kind: 'area', points: area, fill: lit }, ...seams(seam)]);
  const shadows = shadowMarks(plane, area, bodies.filter(({ id }) => !ON_WINDOW.includes(id)), ON_FLOOR, unlitFloor(ground));
  // The stage would throw the shadow of every body: the ones of this floor are chosen here.
  return [{ plane, area, fill: floor, shadow: 'none', marks: [...seams(mix(ground, '#FFFFFF', 0.17)), ...light, ...shadows] }];
}
