/**
 * Pure model of cast.counter v1 (no React): camera, 3D set, cast staging and
 * texts of one frame. Any frame is computed directly from (props, frame), in
 * any seek order; the component only paints the result.
 *
 * The "3D" here is real perspective, not a skin: the shop set is a handful of
 * boxes and quads in world centimetres (floor y = 0, the back wall at
 * z = WALL_Z) projected through a pinhole camera with pitch. Characters are
 * upright billboards drawn by the rig at their projected feet, scaled by the
 * projection, and everything is painted far-to-near (painter's algorithm).
 * Moving the camera between named shots therefore gives true parallax: the
 * wall slides less than the counter, the counter less than the suppliers.
 */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { random } from '../../../time/random.ts';
import { spring } from '../../../time/spring.ts';
import { poseAt, type ActionName, type Expression, type SpeechSpan, type TimedAction } from '../../../elements/character/rig/actions.ts';
import { drawCharacter, type Lighting, type Shape } from '../../../elements/character/rig/body.ts';
import { capsule, ellipse, mixHex, pathD, roundedPoly, type Pt, type Seg } from '../../../elements/character/rig/geom.ts';
import { CUSTOMER_LOOKS, lookOf, type LookPreset } from '../../../elements/character/rig/looks.ts';
import type { TextMark } from '../../../runtime/text-marks.ts';
import type { CounterBlame, CounterProps, CounterShot, CounterSlot, CounterTarget } from './manifest.ts';

const FPS = 30;

// ---------------------------------------------------------------- camera

export interface Cam {
  x: number;
  y: number;
  z: number;
  /** Downward tilt, radians. */
  pitch: number;
  /** Focal length, px. */
  f: number;
  /** Depth in focus (camera space, cm), for the depth-of-field blur of the wall. */
  focus: number;
  /** Screen row of the optical axis (a lens shift: frames a close-up higher without tilting the verticals). */
  cy: number;
}

/**
 * Named shots. `wide` frames the whole shop; `partyN` are medium close-ups of
 * a supplier; `counter` the owner at the till; `queue` pulls back and right to
 * show the whole line. Values were tuned on rendered frames (F6 prototype).
 */
export const SHOTS: Record<CounterShot, Cam> = {
  wide: { x: 0, y: 250, z: -70, pitch: 0.24, f: 1100, focus: 340, cy: 760 },
  // Long lens on the owner from the same spot as `wide`: zooming out to `wide` reveals the suppliers in front.
  counter: { x: -40, y: 250, z: -70, pitch: 0.2, f: 2500, focus: 630, cy: 960 },
  party1: { x: -110, y: 190, z: 40, pitch: 0.12, f: 1150, focus: 250, cy: 520 },
  party2: { x: 10, y: 190, z: 20, pitch: 0.12, f: 1150, focus: 240, cy: 520 },
  party3: { x: 120, y: 190, z: 40, pitch: 0.12, f: 1150, focus: 250, cy: 520 },
  // High and to the right: owner, till and the whole line in frame; the suppliers stay as a blurred foreground.
  queue: { x: 140, y: 380, z: -20, pitch: 0.38, f: 1050, focus: 480, cy: 640 },
};

export interface Projected {
  x: number;
  y: number;
  /** px per cm at that point. */
  s: number;
  /** Distance along the optical axis (cm); painter's order key. */
  depth: number;
}

export function project(cam: Cam, p: readonly [number, number, number]): Projected {
  const dx = p[0] - cam.x;
  const dy = p[1] - cam.y;
  const dz = p[2] - cam.z;
  const sin = Math.sin(cam.pitch);
  const cos = Math.cos(cam.pitch);
  const zc = Math.max(1, dz * cos - dy * sin);
  const yc = dy * cos + dz * sin;
  return { x: 540 + (cam.f * dx) / zc, y: cam.cy - (cam.f * yc) / zc, s: cam.f / zc, depth: zc };
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/**
 * Camera at frame f: from `camera.from` to `camera.to` with an ease-in-out over
 * the first 85% of the scene, plus a slow "operator" drift that is a function of
 * the ABSOLUTE frame, so it continues across a cut instead of restarting.
 */
export function cameraAt(props: Pick<CounterProps, 'camera'>, frame: number, duration: number, absoluteFrame: number): Cam {
  const a = SHOTS[props.camera.from];
  const b = SHOTS[props.camera.to];
  const t = props.camera.from === props.camera.to ? 0 : interpolate(frame, [0, Math.max(1, duration * 0.85)], [0, 1], { easing: Easing.inOut(Easing.cubic) });
  return {
    x: lerp(a.x, b.x, t) + 3.5 * Math.sin(absoluteFrame / 53),
    y: lerp(a.y, b.y, t) + 2.5 * Math.sin(absoluteFrame / 71 + 1),
    z: lerp(a.z, b.z, t) + 3 * Math.sin(absoluteFrame / 89 + 2),
    pitch: lerp(a.pitch, b.pitch, t),
    f: lerp(a.f, b.f, t),
    focus: lerp(a.focus, b.focus, t),
    cy: lerp(a.cy, b.cy, t),
  };
}

// ---------------------------------------------------------------- world

export const WALL_Z = 680;
const WALL = { x0: -620, x1: 700, h: 900 } as const;
export const COUNTER = { x0: -280, x1: 30, z0: 440, z1: 500, h: 100 } as const;
export const OWNER = { x: -60, z: 565, cm: 172 } as const;
const DEVICE = { x: 5, z: 466 } as const;
const PRINTER = { x: -215, z: 468 } as const;
const ROUTER_SHELF = { x0: -430, x1: -300, y: 150 } as const;
const CLOCK = { x: 250, y: 262, r: 30 } as const;
/** Party slots (x, z): left to right; the middle one a step closer, so the three read as a group. */
const PARTY_SPOTS: Record<number, readonly [number, number][]> = {
  2: [
    [-115, 245],
    [115, 245],
  ],
  3: [
    [-112, 300],
    [8, 262],
    [118, 300],
  ],
};
const PARTY_CM = [176, 170, 168] as const;
/** Queue spot i: from the till's end to the right, each one a step farther back (the line recedes in depth). */
export function queueSpot(i: number): [number, number] {
  return [95 + 50 * i, 458 + 12 * i];
}
const QUEUE_CM = [164, 176, 158, 181, 170, 162, 178, 167] as const;
const QUEUE_ACTIONS: readonly ActionName[] = ['arms-crossed', 'check-watch', 'look-phone', 'tap-foot', 'sigh', 'arms-crossed', 'check-watch', 'tap-foot'];
const QUEUE_FACES: readonly Expression[] = ['annoyed', 'tired', 'neutral', 'annoyed', 'tired', 'worried', 'annoyed', 'tired'];
/** Frames a newcomer walks before taking its spot. */
const WALK_IN = 28;

// ---------------------------------------------------------------- words and beats

export function wordClock(words: readonly { index: number; startFrame: number }[], sceneStart: number, duration: number) {
  return (index: number | undefined): number | undefined => {
    if (index === undefined) return undefined;
    const word = words.find((w) => w.index === index);
    if (!word) return undefined;
    const local = word.startFrame - sceneStart;
    return local >= 0 && local < duration ? local : undefined;
  };
}

export interface WordFrames {
  index: number;
  text: string;
  startFrame: number;
  endFrame: number;
}

/** Speech spans (scene-relative) of the words a..b. */
export function spansOf(words: readonly WordFrames[], a: number | undefined, b: number | undefined, sceneStart: number): SpeechSpan[] {
  if (a === undefined || b === undefined) return [];
  return words
    .filter((w) => w.index >= a && w.index <= b)
    .map((w) => ({ start: w.startFrame - sceneStart, end: w.endFrame - sceneStart, letters: w.text.replace(/[^\p{L}\p{N}]/gu, '').length }));
}

export interface Beat extends CounterBlame {
  /** Index in `props.blame` (the lint mark of the bubble points at it). */
  index: number;
  /** Scene-relative start frame. */
  at: number;
  speech: SpeechSpan[];
}

/** Blame beats with their frames; without a word, beat i of n starts at 15% + i·(70% / n) of the scene. */
export function beatsOf(props: Pick<CounterProps, 'blame'>, duration: number, wordAt: (i?: number) => number | undefined, words: readonly WordFrames[], sceneStart: number): Beat[] {
  const n = props.blame.length;
  return props.blame.map((b, i) => ({
    ...b,
    index: i,
    at: wordAt(b.atWord) ?? Math.round(duration * (0.15 + (0.7 * i) / Math.max(1, n))),
    speech: spansOf(words, b.untilWord === undefined ? undefined : (b.atWord ?? b.untilWord), b.untilWord, sceneStart),
  }));
}

// ---------------------------------------------------------------- display list

export type SceneShape = Shape | { kind: 'glow'; cx: number; cy: number; rx: number; ry: number; opacity: number };

export interface TextItem {
  text: string;
  x: number;
  y: number;
  align: 'left' | 'center' | 'right';
  size: number;
  weight: number;
  color: string;
  font: 'display' | 'body' | 'mono';
  spacing: number;
  mark: TextMark;
  /** Pill/bubble behind the text. */
  box?: { fill: string; border?: string; radius: number; padX: number; padY: number };
  scale: number;
}

export interface CounterFrame {
  /** Wall and what hangs on it: blurred by the depth of field. */
  far: SceneShape[];
  farBlur: number;
  /** Floor, counter, people, front to back order already resolved. */
  main: SceneShape[];
  /** People nearer than the focus (foreground of a long shot), blurred by the depth of field. */
  near: SceneShape[];
  nearBlur: number;
  /** Bubble tails and HUD icons, over everything. */
  top: SceneShape[];
  texts: TextItem[];
}

export interface Palette {
  bg: string;
  fg: string;
  accent: string;
  accentHi: string;
  accentDeep: string;
  graphite: string;
  gray600: string;
  lightGray: string;
  muted: string;
}

const fillPoly = (pts: readonly Pt[], color: string, opacity?: number): SceneShape => ({ kind: 'fill', d: pathD(polyPath(pts)), color, ...(opacity === undefined ? {} : { opacity }) });

function polyPath(pts: readonly Pt[]): Seg[] {
  return [{ op: 'M', p: pts[0] }, ...pts.slice(1).map((p) => ({ op: 'L' as const, p })), { op: 'Z' }];
}

type V3 = readonly [number, number, number];

/** Visible faces of an axis-aligned box, each flat-shaded: top lit, the right side catches the brand rim. */
function box(cam: Cam, x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, base: string, pal: Palette, rimAmount = 0.35): SceneShape[] {
  const P = (x: number, y: number, z: number) => project(cam, [x, y, z]);
  const faces: { pts: V3[]; normal: V3; color: string }[] = [
    { pts: [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], normal: [0, 1, 0], color: mixHex(base, pal.fg, 0.12) },
    { pts: [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], normal: [0, 0, -1], color: base },
    { pts: [[x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]], normal: [1, 0, 0], color: mixHex(base, pal.accent, rimAmount) },
    { pts: [[x0, y0, z1], [x0, y0, z0], [x0, y1, z0], [x0, y1, z1]], normal: [-1, 0, 0], color: mixHex(base, pal.bg, 0.45) },
  ];
  const out: SceneShape[] = [];
  for (const face of faces) {
    const c = face.pts[0];
    const toCam = [cam.x - c[0], cam.y - c[1], cam.z - c[2]];
    if (toCam[0] * face.normal[0] + toCam[1] * face.normal[1] + toCam[2] * face.normal[2] <= 0) continue;
    out.push(fillPoly(face.pts.map((p) => P(p[0], p[1], p[2])), face.color));
  }
  return out;
}

/** A thin horizontal band on a plane, as a quad (grid lines without strokes). */
function band(cam: Cam, a: V3, b: V3, half: V3, color: string, opacity: number): SceneShape {
  const pts = [
    [a[0] - half[0], a[1] - half[1], a[2] - half[2]],
    [b[0] - half[0], b[1] - half[1], b[2] - half[2]],
    [b[0] + half[0], b[1] + half[1], b[2] + half[2]],
    [a[0] + half[0], a[1] + half[1], a[2] + half[2]],
  ].map((p) => project(cam, p as unknown as V3));
  return fillPoly(pts, color, opacity);
}

function wallLayer(cam: Cam, pal: Palette, minutes: number, absoluteFrame: number): SceneShape[] {
  const out: SceneShape[] = [];
  const W = (x: number, y: number) => project(cam, [x, y, WALL_Z]);
  const wallColor = mixHex(pal.bg, pal.graphite, 0.42);
  out.push(fillPoly([W(WALL.x0, 0), W(WALL.x1, 0), W(WALL.x1, WALL.h), W(WALL.x0, WALL.h)], wallColor));
  // The Lotus background language on the wall: a faint grid and the red glow from the top-right corner.
  for (let x = WALL.x0 + 40; x < WALL.x1; x += 80) out.push(band(cam, [x, 0, WALL_Z - 0.5], [x, WALL.h, WALL_Z - 0.5], [0.9, 0, 0], pal.fg, 0.035));
  for (let y = 40; y < WALL.h; y += 80) out.push(band(cam, [WALL.x0, y, WALL_Z - 0.5], [WALL.x1, y, WALL_Z - 0.5], [0, 0.9, 0], pal.fg, 0.035));
  const glow = W(470, 360);
  out.push({ kind: 'glow', cx: glow.x, cy: glow.y, rx: 620 * glow.s, ry: 520 * glow.s, opacity: 0.85 });
  // Baseboard.
  out.push(...box(cam, WALL.x0, WALL.x1, 0, 10, WALL_Z - 4, WALL_Z, mixHex(pal.bg, pal.graphite, 0.7), pal, 0.1));

  // Shelf with the router (the real culprit of the story, set up in plain sight), its LEDs and antennas.
  out.push(...box(cam, ROUTER_SHELF.x0, ROUTER_SHELF.x1, ROUTER_SHELF.y - 4, ROUTER_SHELF.y, WALL_Z - 30, WALL_Z, pal.gray600, pal));
  const rx0 = -405;
  const rx1 = -330;
  out.push(...box(cam, rx0, rx1, ROUTER_SHELF.y, ROUTER_SHELF.y + 12, WALL_Z - 26, WALL_Z - 6, pal.graphite, pal));
  for (const ax of [rx0 + 10, rx1 - 10]) {
    const a = project(cam, [ax, ROUTER_SHELF.y + 12, WALL_Z - 12]);
    const b = project(cam, [ax + (ax < -360 ? -6 : 6), ROUTER_SHELF.y + 40, WALL_Z - 12]);
    out.push({ kind: 'fill', d: pathD(capsule(a, b, 1.6 * a.s, 1.3 * b.s)), color: mixHex(pal.graphite, pal.fg, 0.08) });
  }
  for (let i = 0; i < 4; i++) {
    const led = project(cam, [rx0 + 16 + i * 13, ROUTER_SHELF.y + 6, WALL_Z - 26.5]);
    // LED 2 blinks in a fixed rhythm of the absolute frame (on 12 / off 12): activity, no flash (it is tiny).
    const on = i !== 2 || Math.floor(absoluteFrame / 12) % 2 === 0;
    out.push({ kind: 'fill', d: pathD(ellipse(led.x, led.y, 2.2 * led.s, 1.6 * led.s)), color: on ? (i === 2 ? pal.accentHi : pal.lightGray) : pal.gray600 });
  }

  // Product shelves on the right: two boards with boxes of different heights (seeded, fixed).
  for (const y of [120, 205]) {
    out.push(...box(cam, 140, 430, y - 4, y, WALL_Z - 34, WALL_Z, pal.gray600, pal));
    let x = 150;
    let k = 0;
    while (x < 415) {
      const w = 22 + Math.floor(random(`shelf:${y}:${k}:w`) * 26);
      const h = 26 + Math.floor(random(`shelf:${y}:${k}:h`) * 34);
      const tone = random(`shelf:${y}:${k}:c`);
      const color = tone < 0.33 ? pal.graphite : tone < 0.66 ? mixHex(pal.gray600, pal.graphite, 0.5) : mixHex(pal.muted, pal.graphite, 0.55);
      if (x + w > 420) break;
      out.push(...box(cam, x, x + w, y, y + h, WALL_Z - 30, WALL_Z - 8, color, pal, 0.25));
      x += w + 6;
      k++;
    }
  }

  // Wall clock: face, ticks and hands at the scene's time (minute hand turns as the clock prop advances).
  const c = W(CLOCK.x, CLOCK.y);
  const r = CLOCK.r * c.s;
  out.push({ kind: 'fill', d: pathD(ellipse(c.x + 0.12 * r, c.y + 0.1 * r, r * 1.12, r * 1.12)), color: mixHex(pal.bg, pal.graphite, 0.2) });
  out.push({ kind: 'fill', d: pathD(ellipse(c.x, c.y, r * 1.1, r * 1.1)), color: pal.graphite });
  out.push({ kind: 'fill', d: pathD(ellipse(c.x, c.y, r * 0.95, r * 0.95)), color: mixHex(pal.lightGray, pal.graphite, 0.15) });
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const p0 = { x: c.x + Math.sin(a) * r * 0.78, y: c.y - Math.cos(a) * r * 0.78 };
    const p1 = { x: c.x + Math.sin(a) * r * 0.88, y: c.y - Math.cos(a) * r * 0.88 };
    out.push({ kind: 'fill', d: pathD(capsule(p0, p1, r * 0.035, r * 0.035)), color: pal.graphite });
  }
  const hour = ((minutes / 60) % 12) / 12;
  const minute = (minutes % 60) / 60;
  const hand = (turn: number, len: number, w: number, color: string) => {
    const a = turn * Math.PI * 2;
    out.push({ kind: 'fill', d: pathD(capsule({ x: c.x, y: c.y }, { x: c.x + Math.sin(a) * r * len, y: c.y - Math.cos(a) * r * len }, r * w, r * w * 0.7)), color });
  };
  hand(hour, 0.5, 0.075, pal.bg);
  hand(minute, 0.76, 0.055, pal.bg);
  out.push({ kind: 'fill', d: pathD(ellipse(c.x, c.y, r * 0.08, r * 0.08)), color: pal.accent });
  return out;
}

function floorLayer(cam: Cam, pal: Palette): SceneShape[] {
  const out: SceneShape[] = [];
  const F = (x: number, z: number) => project(cam, [x, 0, z]);
  const near = -60;
  const floorColor = mixHex(pal.bg, pal.graphite, 0.26);
  out.push(fillPoly([F(-700, near), F(800, near), F(800, WALL_Z), F(-700, WALL_Z)], floorColor));
  // Tiles: 60 cm grid, a shade lighter, fading with distance by opacity of the bands.
  for (let x = -660; x <= 780; x += 60) out.push(band(cam, [x, 0, near], [x, 0, WALL_Z], [0.9, 0, 0], pal.fg, 0.045));
  for (let z = 0; z < WALL_Z; z += 60) out.push(band(cam, [-700, 0, z], [800, 0, z], [0, 0, 0.9], pal.fg, 0.045));
  // Warm bounce of the glow on the floor near the wall (right), and a soft light pool where the people stand.
  const pool = F(60, 330);
  out.push({ kind: 'glow', cx: F(380, 600).x, cy: F(380, 600).y, rx: 420 * pool.s, ry: 120 * pool.s, opacity: 0.35 });
  return out;
}

function counterLayer(cam: Cam, pal: Palette, frame: number): { depth: number; shapes: SceneShape[] }[] {
  const { x0, x1, z0, z1, h } = COUNTER;
  const out: { depth: number; shapes: SceneShape[] }[] = [];
  const body: SceneShape[] = [];
  const shadow = project(cam, [(x0 + x1) / 2, 0, z0 - 6]);
  body.push({ kind: 'shadow', cx: shadow.x, cy: shadow.y, rx: ((x1 - x0) / 2 + 24) * shadow.s, ry: 16 * shadow.s, opacity: 0.7 });
  body.push(...box(cam, x0, x1, 0, h - 6, z0 + 4, z1, pal.graphite, pal));
  // Brand stripe on the front panel and the worktop overhanging it.
  body.push(band(cam, [x0 + 4, 58, z0 + 3.5], [x1 - 4, 58, z0 + 3.5], [0, 3.2, 0], pal.accent, 1));
  body.push(...box(cam, x0 - 6, x1 + 6, h - 6, h, z0 - 2, z1 + 4, mixHex(pal.muted, pal.graphite, 0.45), pal, 0.25));
  out.push({ depth: project(cam, [(x0 + x1) / 2, h, z1]).depth, shapes: body });

  // Till: base, neck and a screen leaning back toward the owner but angled to the camera; the screen is dead
  // (dark gray) with a warning sign drawn as shapes (a tiny text would be unreadable and fail the 24 px lint).
  const till: SceneShape[] = [];
  const { x, z } = DEVICE;
  till.push(...box(cam, x - 20, x + 20, h, h + 7, z - 14, z + 12, pal.bg, pal));
  till.push(...box(cam, x - 3, x + 3, h + 7, h + 22, z - 2, z + 4, pal.gray600, pal));
  const s0 = project(cam, [x - 26, h + 20, z - 4]);
  const s1 = project(cam, [x + 26, h + 20, z - 4]);
  const s2 = project(cam, [x + 26, h + 54, z + 6]);
  const s3 = project(cam, [x - 26, h + 54, z + 6]);
  till.push(fillPoly([s0, s1, s2, s3], pal.bg));
  const inset = (p: Projected, q: Projected, k: number) => ({ x: lerp(p.x, q.x, k), y: lerp(p.y, q.y, k) });
  const i0 = inset(s0, s2, 0.07);
  const i1 = inset(s1, s3, 0.07);
  const i2 = inset(s2, s0, 0.07);
  const i3 = inset(s3, s1, 0.07);
  const pulse = 0.5 + 0.5 * Math.sin((frame / 30) * Math.PI);
  till.push(fillPoly([i0, i1, i2, i3], mixHex(pal.gray600, pal.graphite, 0.35 + 0.15 * pulse)));
  const cx = (i0.x + i1.x + i2.x + i3.x) / 4;
  const cy = (i0.y + i1.y + i2.y + i3.y) / 4;
  const sz = Math.abs(i2.y - i1.y) * 0.62;
  till.push({ kind: 'fill', d: pathD(roundedPoly([{ x: cx, y: cy - sz * 0.55 }, { x: cx + sz * 0.6, y: cy + sz * 0.5 }, { x: cx - sz * 0.6, y: cy + sz * 0.5 }], sz * 0.12)), color: pal.muted });
  till.push({ kind: 'fill', d: pathD(capsule({ x: cx, y: cy - sz * 0.22 }, { x: cx, y: cy + sz * 0.12 }, sz * 0.07, sz * 0.06)), color: pal.graphite });
  till.push({ kind: 'fill', d: pathD(ellipse(cx, cy + sz * 0.3, sz * 0.075, sz * 0.075)), color: pal.graphite });
  out.push({ depth: project(cam, [x, h, z - 14]).depth, shapes: till });

  // Receipt printer with a stuck paper strip (the device whose address changed, set up for scenes 07–08).
  const printer: SceneShape[] = [];
  const p = PRINTER;
  printer.push(...box(cam, p.x - 15, p.x + 15, h, h + 14, p.z - 12, p.z + 14, mixHex(pal.lightGray, pal.graphite, 0.55), pal));
  printer.push(...box(cam, p.x - 9, p.x + 9, h + 14, h + 15.5, p.z - 2, p.z + 2, pal.bg, pal));
  const paperA = project(cam, [p.x - 7, h + 15, p.z]);
  const paperB = project(cam, [p.x + 7, h + 15, p.z]);
  const paperC = project(cam, [p.x + 7, h + 27, p.z - 4]);
  const paperD = project(cam, [p.x - 7, h + 27, p.z - 4]);
  printer.push(fillPoly([paperA, paperB, paperC, paperD], pal.fg));
  out.push({ depth: project(cam, [p.x, h, p.z - 12]).depth, shapes: printer });
  return out;
}

// ---------------------------------------------------------------- cast

interface Actor {
  key: string;
  look: LookPreset;
  x: number;
  z: number;
  cm: number;
  /** −1 … 1, signed width of the mirror (a turn squeezes through 0 for a few frames). */
  facing: number;
  timeline: TimedAction[];
  speech: SpeechSpan[];
  /** 0 … 1+ height multiplier of a pop entrance (spring with overshoot). */
  grow: number;
  /** Extra squash and stretch of the entrance. */
  stretch: number;
}

/** Facing that changes at given frames, swinging through 0 over TURN frames (the paper-turn cheat). */
const TURN = 5;
export function facingAt(changes: readonly { at: number; facing: 1 | -1 }[], frame: number, initial: 1 | -1): number {
  let prev: 1 | -1 = initial;
  let current: { at: number; facing: 1 | -1 } | null = null;
  for (const change of changes) {
    if (change.at > frame) break;
    if (current) prev = current.facing;
    current = change;
  }
  if (!current || current.facing === prev) return current ? current.facing : initial;
  const t = Math.min(1, (frame - current.at) / TURN);
  return lerp(prev, current.facing, Easing.inOut(Easing.quad)(t));
}

export function partySpot(count: number, index: number): [number, number] {
  const spots = PARTY_SPOTS[count] ?? PARTY_SPOTS[3];
  return spots[Math.min(index, spots.length - 1)] as [number, number];
}

function slotIndex(slot: CounterSlot): number {
  return slot === 'party1' ? 0 : slot === 'party2' ? 1 : 2;
}

/** World x of a target, for facing decisions. */
function targetX(target: CounterTarget, count: number): number | undefined {
  if (target === 'owner') return OWNER.x;
  if (target === 'device') return DEVICE.x;
  if (target === 'none') return undefined;
  return partySpot(count, slotIndex(target))[0];
}

function minutesOf(hhmm: string): number {
  const [h, m] = hhmm.split(':').map((v) => Number.parseInt(v, 10));
  return (Number.isFinite(h) ? h : 0) * 60 + (Number.isFinite(m) ? m : 0);
}

/** Clock minutes at frame f: linear over the scene, whole minutes (the mostrador and the hands agree). */
export function clockMinutes(props: Pick<CounterProps, 'clock'>, frame: number, duration: number): number | undefined {
  if (!props.clock) return undefined;
  const a = minutesOf(props.clock.from);
  let b = minutesOf(props.clock.to);
  if (b < a) b += 24 * 60;
  return Math.floor(interpolate(frame, [0, Math.max(1, duration - 1)], [a, b]));
}

export function formatClock(minutes: number): string {
  const m = ((minutes % (24 * 60)) + 24 * 60) % (24 * 60);
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}

/** People in the queue at frame f and when the newest ones arrive: one by one, evenly over the scene. */
export function queueArrivals(queue: CounterProps['queue'], duration: number): number[] {
  const extra = Math.max(0, queue.to - queue.from);
  const arrivals: number[] = [];
  for (let i = 0; i < extra; i++) arrivals.push(Math.round((duration * (i + 0.6)) / (extra + 0.6)) - WALK_IN);
  return arrivals;
}

function buildCast(props: CounterProps, frame: number, duration: number, beats: readonly Beat[], wordAt: (i?: number) => number | undefined): Actor[] {
  const actors: Actor[] = [];
  const count = props.parties.length;
  const enterAt = wordAt(props.enterAtWord) ?? (props.enterAtWord === undefined ? undefined : Math.round(duration * 0.35));
  const chaosAt = props.chaos ? (wordAt(props.chaos.atWord) ?? 0) : undefined;

  // ---- owner: faces the till or whoever speaks.
  const ownerTimeline: TimedAction[] = (props.owner.actions ?? []).map((a) => ({ action: a.action, from: wordAt(a.atWord) ?? 0, expression: a.expression }));
  const ownerTurns: { at: number; facing: 1 | -1 }[] = [];
  for (const beat of beats) {
    const sx = partySpot(count, slotIndex(beat.from))[0];
    ownerTurns.push({ at: beat.at, facing: sx < OWNER.x ? -1 : 1 });
  }
  actors.push({ key: 'owner', look: props.owner.look ?? 'owner', x: OWNER.x, z: OWNER.z, cm: OWNER.cm, facing: facingAt(ownerTurns, frame, 1), timeline: ownerTimeline, speech: [], grow: 1, stretch: 1 });

  // ---- queue: the ones already there idle impatiently; newcomers walk in from the right.
  const arrivals = queueArrivals(props.queue, duration);
  const total = Math.max(props.queue.from, props.queue.to);
  for (let i = 0; i < total; i++) {
    const isNew = i >= props.queue.from;
    const arrive = isNew ? arrivals[i - props.queue.from] : Number.NEGATIVE_INFINITY;
    if (frame < arrive) continue;
    const [sx, sz] = queueSpot(i);
    const walking = frame < arrive + WALK_IN;
    const x = walking ? interpolate(frame, [arrive, arrive + WALK_IN], [sx + 320, sx], { easing: Easing.out(Easing.quad) }) : sx;
    const settle = Number.isFinite(arrive) ? arrive + WALK_IN : -Math.round(random(`queue:${i}:t0`) * 40) - 20;
    const timeline: TimedAction[] = walking
      ? [{ action: 'walk', from: arrive }]
      : [{ action: QUEUE_ACTIONS[i % QUEUE_ACTIONS.length], from: settle, expression: QUEUE_FACES[i % QUEUE_FACES.length] }];
    actors.push({ key: `q${i}`, look: CUSTOMER_LOOKS[i % CUSTOMER_LOOKS.length], x, z: sz, cm: QUEUE_CM[i % QUEUE_CM.length], facing: -1, timeline, speech: [], grow: 1, stretch: 1 });
  }

  // ---- parties.
  props.parties.forEach((party, index) => {
    const slot = (['party1', 'party2', 'party3'] as const)[index];
    const [px, pz] = partySpot(count, index);
    // Default facing: toward the center of the group.
    const groupCenter = 0;
    const initial: 1 | -1 = px < groupCenter ? 1 : px > groupCenter ? -1 : -1;
    const turns: { at: number; facing: 1 | -1 }[] = [];
    const timeline: TimedAction[] = [];
    let speech: SpeechSpan[] = [];
    for (const beat of beats) {
      if (beat.from === slot) {
        const tx = targetX(beat.to, count);
        if (tx !== undefined && tx !== px) turns.push({ at: Math.max(0, beat.at - 4), facing: tx < px ? -1 : 1 });
        const gesture: ActionName = beat.gesture === 'talk' ? 'talk' : beat.gesture;
        timeline.push({ action: 'talk', from: Math.max(0, beat.at - 10), expression: 'annoyed' });
        timeline.push({ action: gesture, from: beat.at, expression: beat.gesture === 'thumbs-up' ? 'smug' : beat.gesture === 'shrug' ? 'worried' : 'annoyed' });
        speech = speech.concat(beat.speech);
      } else {
        // Listeners turn to the speaker; the one being pointed at recoils when the finger lands.
        const sx = partySpot(count, slotIndex(beat.from))[0];
        turns.push({ at: beat.at + 2, facing: sx < px ? -1 : 1 });
        if (beat.to === slot && beat.gesture === 'point') {
          timeline.push({ action: 'recoil', from: beat.at + 7, expression: 'surprised' });
          timeline.push({ action: 'idle', from: beat.at + 30, expression: 'annoyed' });
        }
      }
    }
    if (chaosAt !== undefined) {
      // Everyone accuses the next one (the last the first), re-jabbing every 26 frames, de-synced by slot.
      const next = props.parties.length === 2 ? 1 - index : (index + 1) % 3;
      const nx = partySpot(count, next)[0];
      turns.push({ at: chaosAt + index * 3, facing: nx < px ? -1 : 1 });
      for (let k = 0; chaosAt + index * 7 + k * 26 < duration; k++) {
        timeline.push({ action: 'point', from: chaosAt + index * 7 + k * 26, expression: 'annoyed' });
      }
    }
    turns.sort((a, b) => a.at - b.at);
    timeline.sort((a, b) => a.from - b.from);
    let grow = 1;
    let stretch = 1;
    if (enterAt !== undefined) {
      const at = enterAt + index * 4;
      if (frame < at) return;
      grow = spring({ frame: frame - at, fps: FPS, config: { mass: 0.6, stiffness: 210, damping: 12 } });
      stretch = 1 + 0.35 * (1 - Math.min(1, grow)) - 0.12 * Math.max(0, grow - 1) * 4;
    }
    actors.push({ key: `p${index}`, look: party.look, x: px, z: pz, cm: PARTY_CM[index % PARTY_CM.length], facing: facingAt(turns, frame, initial), timeline, speech, grow, stretch });
  });
  return actors;
}

function drawActor(actor: Actor, cam: Cam, frame: number, color: (v: string) => string, light: Lighting, prefix: string): { depth: number; shapes: Shape[]; head: Projected; feet: Projected } {
  const feet = project(cam, [actor.x, 0, actor.z]);
  const pose = poseAt(actor.timeline, frame, `${prefix}:${actor.key}`, actor.speech);
  const posed = { ...pose, stretch: pose.stretch * actor.stretch };
  const height = feet.s * actor.cm * Math.max(0, actor.grow);
  const facing = (Math.sign(actor.facing) || 1) as 1 | -1;
  const squeeze = Math.max(0.12, Math.abs(actor.facing));
  const shapes = height < 1 ? [] : drawCharacter({ look: lookOf(actor.look), pose: posed, x: feet.x, y: feet.y, height, facing, squeeze, color, light, key: `${prefix}-${actor.key}` });
  const head = { ...feet, y: feet.y - height * 0.98 };
  return { depth: feet.depth, shapes, head, feet };
}

// ---------------------------------------------------------------- frame

/** Screen zones of the HUD texts (conservative safe area: x 70 … 880, y 200 … 1380). */
// Overline (left) and clock readout (right) share the top row, so speech bubbles can rise up to y ≈ 300.
const OVERLINE = { x: 82, y: 262, size: 34 } as const;
const HUD_CLOCK = { right: 876, y: 262, size: 38 } as const;
const TAG = { x: 540, y: 1405, size: 28 } as const;
const LABEL_SIZE = 32;
const BUBBLE_SIZE = 42;
const SAFE = { x0: 70, x1: 880, y0: 200, y1: 1380 } as const;

/** Width estimate of a one-line text (Exo 2 average advance ≈ 0.58 em; caps with tracking a bit more). */
export function textWidth(text: string, size: number, spacing = 0): number {
  return text.length * size * (0.58 + spacing);
}

export interface CounterInput {
  props: CounterProps;
  frame: number;
  duration: number;
  absoluteFrame: number;
  words: readonly WordFrames[];
  color: (token: string) => string;
  /** Unique per scene in the page (clip-path ids). */
  prefix: string;
}

export function counterFrame(input: CounterInput): CounterFrame {
  const { props, frame, duration, absoluteFrame, words, color, prefix } = input;
  const pal: Palette = {
    bg: color('bg'),
    fg: color('fg'),
    accent: color('accent'),
    accentHi: color('accentHi'),
    accentDeep: color('accentDeep'),
    graphite: color('graphite'),
    gray600: color('gray600'),
    lightGray: color('lightGray'),
    muted: color('muted'),
  };
  const sceneStart = absoluteFrame - frame;
  const wordAt = wordClock(words, sceneStart, duration);
  const cam = cameraAt(props, frame, duration, absoluteFrame);
  const beats = beatsOf(props, duration, wordAt, words, sceneStart);
  const minutes = clockMinutes(props, frame, duration);
  const light: Lighting = { rim: mixHex(pal.accent, pal.fg, 0.25), dark: mixHex(pal.bg, pal.accentDeep, 0.18), shade: 1, highlight: pal.fg };

  const far = wallLayer(cam, pal, minutes ?? 17 * 60 + 40, absoluteFrame);
  // Depth of field: the wall softens as the focus comes forward (close-ups), never fully sharp nor mush.
  const farBlur = Math.round(Math.max(0.4, Math.min(3.2, 3.4 * (1 - cam.focus / (WALL_Z - cam.z)))) * 10) / 10;

  const items: { depth: number; shapes: SceneShape[] }[] = [];
  items.push(...counterLayer(cam, pal, frame));
  const cast = buildCast(props, frame, duration, beats, wordAt).map((actor) => ({ actor, drawn: drawActor(actor, cam, frame, color, light, prefix) }));
  // Depth of field in front: people much nearer than the focus (the suppliers in the queue shot) go to a blurred
  // layer painted last. They are the nearest things in the set, so the painter's order still holds.
  const nearLimit = cam.focus * 0.72;
  const nearItems: { depth: number; shapes: SceneShape[] }[] = [];
  for (const { drawn } of cast) (drawn.depth < nearLimit ? nearItems : items).push({ depth: drawn.depth, shapes: drawn.shapes });
  items.sort((a, b) => b.depth - a.depth);
  nearItems.sort((a, b) => b.depth - a.depth);
  const main: SceneShape[] = [...floorLayer(cam, pal), ...items.flatMap((item) => item.shapes)];
  const near = nearItems.flatMap((item) => item.shapes);
  const nearBlur = nearItems.length === 0 ? 0 : Math.round(Math.min(5, 9 * (1 - Math.min(...nearItems.map((i) => i.depth)) / cam.focus)) * 10) / 10;

  const top: SceneShape[] = [];
  const texts: TextItem[] = [];

  // ---- labels: fixed screen size, only where they fit the safe area and do not collide with one already
  // placed. The speaker's label goes first, then the till's status, then the other parties.
  const placed: { x0: number; x1: number; y0: number; y1: number }[] = [];
  const place = (x: number, y: number, w: number, h: number) => {
    const r = { x0: x - w / 2, x1: x + w / 2, y0: y - h / 2, y1: y + h / 2 };
    if (r.x0 < SAFE.x0 || r.x1 > SAFE.x1 || r.y0 < SAFE.y0 + 100 || r.y1 > SAFE.y1) return false;
    if (placed.some((o) => r.x0 < o.x1 + 8 && r.x1 > o.x0 - 8 && r.y0 < o.y1 + 6 && r.y1 > o.y0 - 6)) return false;
    placed.push(r);
    return true;
  };
  const speakingSlot = [...beats].filter((b) => frame >= b.at).sort((a, b) => a.at - b.at).pop()?.from;
  const partyLabels = cast
    .filter(({ actor }) => actor.key.startsWith('p') && actor.grow >= 0.95)
    .sort((a, b) => Number(b.actor.key === `p${speakingSlot ? slotIndex(speakingSlot) : -1}`) - Number(a.actor.key === `p${speakingSlot ? slotIndex(speakingSlot) : -1}`));
  const labelItem = (text: string, x: number, y: number, prop: string, fill: string, scale = 1): TextItem => ({
    text, x, y, align: 'center', size: LABEL_SIZE, weight: 700, color: pal.fg, font: 'display', spacing: 0.14, scale, mark: { prop, maxLines: 1 },
    box: { fill, border: mixHex(pal.graphite, pal.fg, 0.12), radius: 999, padX: 18, padY: 5 },
  });
  const labelW = (text: string) => textWidth(text, LABEL_SIZE, 0.14) + 36;
  const status = (props.device.status ?? 'PAROU').toUpperCase();
  const pending: (() => void)[] = [];
  for (const [order, { actor, drawn }] of partyLabels.entries()) {
    const index = Number.parseInt(actor.key.slice(1), 10);
    const text = props.parties[index].label.toUpperCase();
    const add = () => {
      if (drawn.depth < nearLimit) return;
      const y = drawn.head.y - 34;
      if (place(drawn.head.x, y, labelW(text), 50)) texts.push(labelItem(text, drawn.head.x, y, `/parties/${index}/label`, mixHex(pal.bg, pal.graphite, 0.6)));
    };
    if (order === 0 && speakingSlot) add();
    else pending.push(add);
  }
  if (status) {
    const anchor = project(cam, [DEVICE.x, COUNTER.h + 66, DEVICE.z]);
    if (place(anchor.x, anchor.y, labelW(status), 50)) texts.push(labelItem(status, anchor.x, anchor.y, '/device/status', pal.gray600));
  }
  for (const add of pending) add();

  // ---- speech bubble of the latest beat that has started (stays until the scene ends).
  const active = [...beats].filter((b) => b.say && frame >= b.at).sort((a, b) => a.at - b.at).pop();
  if (active?.say) {
    const speaker = cast.find(({ actor }) => actor.key === `p${slotIndex(active.from)}`);
    if (speaker) {
      const pop = spring({ frame: frame - active.at, fps: FPS, config: { mass: 0.5, stiffness: 240, damping: 13 } });
      const w = textWidth(active.say, BUBBLE_SIZE) + 56;
      const headX = speaker.drawn.head.x;
      const y = Math.max(SAFE.y0 + 125, speaker.drawn.head.y - 120);
      const x = Math.min(SAFE.x1 - w / 2, Math.max(SAFE.x0 + w / 2, headX));
      texts.push({ text: active.say, x, y, align: 'center', size: BUBBLE_SIZE, weight: 700, color: pal.bg, font: 'display', spacing: 0, scale: pop, mark: { prop: `/blame/${active.index}/say`, maxLines: 1 }, box: { fill: pal.fg, radius: 30, padX: 28, padY: 14 } });
      if (pop > 0.2) {
        // Tail from the bubble's lower edge toward the speaker's mouth.
        const baseY = y + BUBBLE_SIZE * 0.5 + 12;
        const tipX = lerp(x, headX, 0.85);
        const tipY = Math.min(speaker.drawn.head.y + 10, baseY + 70) ;
        const k = Math.min(1, pop);
        top.push(fillPoly([{ x: x - 22 * k + (headX - x) * 0.25, y: baseY - 6 }, { x: x + 22 * k + (headX - x) * 0.25, y: baseY - 6 }, { x: lerp(x, tipX, k), y: lerp(baseY, tipY, k) }], pal.fg));
      }
    }
  }

  // ---- HUD: overline, clock readout, tag.
  if (props.overline) {
    texts.push({ text: `— ${props.overline.toUpperCase()}`, x: OVERLINE.x, y: OVERLINE.y, align: 'left', size: OVERLINE.size, weight: 700, color: pal.fg, font: 'display', spacing: 0.2, scale: 1, mark: { prop: '/overline', maxLines: 1 } });
  }
  if (minutes !== undefined) {
    // On a dark pill: in a close-up the wall clock of the set can pass right behind the readout.
    texts.push({ text: formatClock(minutes), x: HUD_CLOCK.right, y: HUD_CLOCK.y, align: 'right', size: HUD_CLOCK.size, weight: 600, color: pal.lightGray, font: 'mono', spacing: 0.02, scale: 1, mark: { prop: '/clock/to', maxLines: 1 }, box: { fill: mixHex(pal.bg, pal.graphite, 0.5), radius: 999, padX: 16, padY: 4 } });
    // Clock icon left of the readout, its hand turning with the minutes.
    const cx = HUD_CLOCK.right - textWidth('00:00', HUD_CLOCK.size, 0.02) - 62;
    const r = 17;
    top.push({ kind: 'fill', d: pathD([...ellipse(cx, HUD_CLOCK.y, r, r), ...ellipse(cx, HUD_CLOCK.y, r - 4, r - 4)]), color: pal.accentHi, evenOdd: true });
    const a = ((minutes % 60) / 60) * Math.PI * 2;
    top.push({ kind: 'fill', d: pathD(capsule({ x: cx, y: HUD_CLOCK.y }, { x: cx + Math.sin(a) * 9, y: HUD_CLOCK.y - Math.cos(a) * 9 }, 2, 1.8)), color: pal.accentHi });
    top.push({ kind: 'fill', d: pathD(capsule({ x: cx, y: HUD_CLOCK.y }, { x: cx, y: HUD_CLOCK.y - 6 }, 2, 1.8)), color: pal.accentHi });
  }
  if (props.tag) {
    texts.push({ text: props.tag, x: TAG.x, y: TAG.y, align: 'center', size: TAG.size, weight: 500, color: pal.muted, font: 'body', spacing: 0.02, scale: 1, mark: { prop: '/tag', maxLines: 1, role: 'secondary' }, box: { fill: mixHex(pal.bg, pal.graphite, 0.35), radius: 999, padX: 14, padY: 3 } });
  }
  return { far, farBlur, main, near, nearBlur, top, texts };
}
