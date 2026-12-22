/** What is on the repair bench at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { base, BASE, battery, batteryPlug, blanket, board, cooler, COOLER, coolerPlace, heat, memory, nameTag, PLANK, PORT, screw, screwdriver, STAND, storage, toolStand, tray } from '../objects/repair.ts';
import { between, type Camera } from '../perspective/camera.ts';
import { withShadows } from '../perspective/relief.ts';
import type { Solid } from '../perspective/solid.ts';
import type { BENCH_VIEWS } from './manifest.ts';

export const TABLE = { box: { x: -1240, y: -640, w: 2300, d: 2300 }, r: 34, h: 46, module: 288 } as const;

const SEEN_AT = { screen: { x: 540, y: 848 }, focal: 1700, target: { x: 0, y: 0 } } as const;
export const VIEWS: Record<(typeof BENCH_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, distance: 2160, pitch: 47, yaw: -26 },
  low: { ...SEEN_AT, distance: 2100, pitch: 53, yaw: -32 },
  top: { ...SEEN_AT, distance: 2130, pitch: 42, yaw: -19 },
  close: { ...SEEN_AT, distance: 2050, pitch: 47, yaw: -24 },
};

export interface BenchCues {
  name: number;
  seat: number;
  screw: number;
  plug: number;
  spin: number;
}

export const NOTEBOOK = { x: -BASE.w / 2, y: -BASE.d / 2 } as const;
/** Corner of the cooler in its place, and the top of the board it lies on. */
export const SEAT = { x: NOTEBOOK.x + 166, y: NOTEBOOK.y + 40, z: BASE.floor + PLANK.h } as const;
/** Feet and height of a character on the bench: in front of the left corner of the notebook, away from the cooler. */
export const PERSON = { x: -560, y: 500, height: 700 } as const;
const HOVER = 170;
const LEAVES = 9;
const FALLS = 7;

/** Frames of the screwdriver: out of the stand, over the bench, down; each screw; to the next one; and back. */
const DRIVER = { lift: 4, travel: 7, down: 3, turn: 8, hop: 5 } as const;
const ARRIVES = DRIVER.lift + DRIVER.travel + DRIVER.down;
const SCREW_OUT = 16;
const STOOL = { x: -470, y: -460 } as const;
const REST = { x: STOOL.x + STAND.slots[2], y: STOOL.y + STAND.d / 2, z: 16 } as const;
/** Height of its tip on the way: over the stand and the fan, and low enough not to go behind the title. */
const HIGH = 76;

/** Degrees the fan turns by frame, once at speed: below half of the distance of two blades, or it would seem to go back. */
const SPEED = 21;
const SPEEDS_UP = 18;
/** The heat leaves after the fan is at speed. */
const HEATS = 14;

export function benchCamera(from: Camera, to: Camera, frame: number, frames: number): Camera {
  return between(from, to, interpolate(frame, [0, Math.max(1, frames - 1)], [0, 1], { easing: Easing.inOut(Easing.sine) }));
}

interface Spot {
  x: number;
  y: number;
  z: number;
}

const mixSpot = (a: Spot, b: Spot, t: number): Spot => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t });

export function benchSolids(move: Pick<BrandMove, 'motion'>, camera: Camera, frame: number, cues: BenchCues, label: { text: string; size: number }, accent: string): Solid[] {
  const ease = cubicBezier(...move.motion.enterCurve);
  const run = (at: number, frames: number, easing: (t: number) => number = ease) => (frame <= at ? 0 : interpolate(frame, [at, at + frames], [0, 1], { easing }));
  const smooth = Easing.inOut(Easing.sine);

  // On frame 0 the cooler is already on the way out: the scene starts with something happening.
  const lifted = run(-2, LEAVES) * (1 - run(cues.seat, FALLS));
  const at = { ...SEAT, z: SEAT.z + HOVER * lifted };

  // The screwdriver only comes when the cooler is down, however close the two words are.
  const first = Math.max(cues.screw, cues.seat + FALLS + ARRIVES);
  const each = DRIVER.turn + DRIVER.hop;
  const holes = COOLER.ears.map((ear) => ({ x: at.x + ear.x + COOLER.ear / 2, y: at.y + ear.y + COOLER.ear / 2, z: at.z + 10 }));
  const driven = holes.map((_, i) => run(first + i * each, DRIVER.turn, (t) => t));
  const heads = holes.map((hole, i) => ({ ...hole, z: hole.z + SCREW_OUT * (1 - driven[i]) + 7 }));
  const leaves = first - ARRIVES;
  const last = first + 2 * each + DRIVER.turn;
  const driver = ((): Spot => {
    const above = (spot: Spot): Spot => ({ ...spot, z: HIGH });
    if (frame < leaves + DRIVER.lift) return mixSpot(REST, above(REST), run(leaves, DRIVER.lift, smooth));
    if (frame < first - DRIVER.down) return mixSpot(above(REST), above(heads[0]), run(leaves + DRIVER.lift, DRIVER.travel, smooth));
    if (frame < first) return mixSpot(above(heads[0]), heads[0], run(first - DRIVER.down, DRIVER.down));
    if (frame < last) {
      const i = Math.floor((frame - first) / each);
      const hop = run(first + i * each + DRIVER.turn, DRIVER.hop, smooth);
      if (hop === 0) return heads[i];
      const spot = mixSpot(heads[i], heads[i + 1], hop);
      return { ...spot, z: spot.z + 4 * 50 * hop * (1 - hop) };
    }
    if (frame < last + DRIVER.down) return mixSpot(heads[2], above(heads[2]), run(last, DRIVER.down, smooth));
    if (frame < last + DRIVER.down + DRIVER.travel) return mixSpot(above(heads[2]), above(REST), run(last + DRIVER.down, DRIVER.travel, smooth));
    return mixSpot(above(REST), REST, run(last + DRIVER.down + DRIVER.travel, DRIVER.lift + 2, smooth));
  })();
  const turned = driven.reduce((sum, t) => sum + t, 0) * 300;

  const plugged = run(cues.plug - 6, 6);
  const since = Math.max(0, frame - Math.max(cues.spin, cues.seat + FALLS));
  const spin = 20 + (since < SPEEDS_UP ? (SPEED * since ** 2) / (2 * SPEEDS_UP) : SPEED * (since - SPEEDS_UP / 2));

  // The screwdriver is out of the way before the air crosses it.
  const warm = Math.max(cues.spin + HEATS, cues.seat + FALLS + HEATS, last + DRIVER.down + DRIVER.travel + DRIVER.lift + 2);

  const cell = { x: NOTEBOOK.x + 36, y: NOTEBOOK.y + 344, z: BASE.floor };
  const port = { x: NOTEBOOK.x + PORT.x, y: NOTEBOOK.y + PORT.y, z: SEAT.z };
  const solids: Solid[] = [
    base(NOTEBOOK),
    board({ ...NOTEBOOK, z: BASE.floor }, { x: SEAT.x - NOTEBOOK.x, y: SEAT.y - NOTEBOOK.y, marks: lifted > 0 ? coolerPlace(accent) : [] }, frame >= cues.plug, accent),
    battery(cell, accent),
    batteryPlug(port, 1 - plugged, cell.y - port.y),
    cooler(at, camera, spin, accent),
    ...heat(at, frame - warm, accent),
    ...holes.map((hole, i) => screw(`parafuso ${i + 1}`, hole, i * 25 + driven[i] * 300, SCREW_OUT * (1 - driven[i]))),
    toolStand(STOOL),
    screwdriver(driver, turned, frame < leaves + DRIVER.lift || frame >= last + DRIVER.down + DRIVER.travel ? STAND.h : 0, accent),
    ...(frame < cues.name ? [] : [nameTag({ x: -64, y: 312, z: 190 * (1 - run(cues.name - 1, FALLS)) }, { ...label, prop: '/label' }, accent)]),
    storage({ x: NOTEBOOK.x + 648, y: NOTEBOOK.y + 360, z: BASE.floor }, accent),
    blanket({ x: -720, y: 640 }, { w: 800, d: 336 }),
    memory({ x: -650, y: 730, z: 8, turn: 5 }, accent),
    tray({ x: -230, y: 702, z: 8, turn: -6 }, camera),
  ];
  return withShadows(solids, ['base', 'placa', 'bateria', 'cooler', 'manta', 'suporte', 'etiqueta']);
}
