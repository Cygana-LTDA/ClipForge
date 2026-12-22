/** What is in the server room at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { pointOnPolyline, polylineLength, type Pt } from '../../diagram/path.ts';
import { cableLook, outlet, OUTLET, plug, PLUG, rack, RACK_SIZE, spool, tag } from '../objects/network.ts';
import { facing, join, lying, type Body, type Light } from '../perspective/body.ts';
import { cable, CABLE, stretch } from '../perspective/cable.ts';
import type { Camera, V3 } from '../perspective/camera.ts';
import { rect, times, type Mark } from '../perspective/marks.ts';
import type { Place } from '../perspective/RoomStage.tsx';
import { mix } from '../perspective/solid.ts';
import type { ROOM_VIEWS } from './manifest.ts';

/** The wall is y 0 and looks to the viewer; its px go from the point the camera looks at, down. */
export const WALL = facing([0, 0, 0]);
export const FLOOR = 818;
export const RACK_AT = { x: -520, top: 408 } as const;
export const OUTLET_AT = { x: -446, y: -262 } as const;
export const TAG_AT = { x: -446, y: 40 } as const;

/** Light of the ceiling, from the front and a little from the left. */
export const LIGHT: Light = [0.5, -1, -0.9];

const SEEN_AT = { screen: { x: 540, y: 900 }, focal: 1900, distance: 2000 } as const;
export const VIEWS: Record<(typeof ROOM_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, target: { x: -60, y: 0 }, distance: 2120, pitch: 84, yaw: 12 },
  side: { ...SEEN_AT, target: { x: -70, y: 0 }, pitch: 82, yaw: 24 },
  outlet: { ...SEEN_AT, target: { x: -80, y: 0 }, distance: 1890, pitch: 86, yaw: 10 },
  rack: { ...SEEN_AT, target: { x: -80, y: 0 }, screen: { x: 540, y: 880 }, distance: 1900, pitch: 78, yaw: 17 },
};
/** With a person the camera stays farther and turns less: the nearer a point is, the more a turn moves it. */
export const beside = (camera: Camera): Camera => ({ ...camera, distance: camera.distance * 0.35 + 1400, yaw: 12 + (camera.yaw - 12) * 0.08, pitch: 85 });

/** Feet and height on the floor, right of the rack and of the cable: nothing in front of the person, and nothing of the scene behind. */
export const PERSON = { x: 266, y: 330, z: -FLOOR, height: 950 } as const;
/** A person has the lamp almost overhead, so the shadow ends before the wall. */
export const PERSON_LIGHT: Light = [0.12, -0.3, -1];

export interface RoomCues {
  plug: number;
  link: number;
  signal: number;
  done: number;
  tag: number;
}

const portY = OUTLET_AT.y + OUTLET.port;
const outletRight = OUTLET_AT.x + OUTLET.w;
const side = RACK_AT.x + RACK_SIZE.w;
/** Up the wall at `x`, one elbow, and to the port. */
const upTo = (x: number, elbow: number): readonly Pt[] => [{ x, y: portY + elbow }, { x: x - elbow, y: portY }, { x: outletRight + PLUG.boot, y: portY }];

export interface Layout {
  /** Way of the cable on the wall, from the rack to the port. */
  way: readonly Pt[];
  /** Where the plug waits, px of cable before the end: past the elbow, so it is already straight. */
  gap: number;
  /** The spool of cable on the floor, right of the rack. */
  spool: boolean;
}
/** Alone, the cable leaves the side of the rack and goes round the band of the caption. */
export const ALONE: Layout = { way: [{ x: side, y: 520 }, { x: side + 66, y: 520 }, { x: side + 156, y: 430 }, ...upTo(side + 156, 76)], gap: 74, spool: true };
/** With a person: they take the right side, the cable comes up from behind the rack and the caption is on the wall between the label and the rack. */
export const TOGETHER: Layout = { way: [{ x: side - 34, y: RACK_AT.top - 8 }, ...upTo(side - 34, 36)], gap: 64, spool: false };
export const layoutOf = (person: boolean): Layout => (person ? TOGETHER : ALONE);

const CLICK = 9;

type Move = Pick<BrandMove, 'motion'>;

const progress = (frame: number, from: number, to: number) => (frame <= from ? 0 : interpolate(frame, [from, Math.max(from + 1, to)], [0, 1]));

/** Length of cable on the wall. It is already on its way on frame 0, stops short of the port and enters on its frame. */
function laidLength(move: Move, { way, gap }: Layout, frame: number, plugAt: number): number {
  const total = polylineLength(way);
  const reach = Math.min(46, Math.max(2, plugAt - CLICK));
  const near = interpolate(Math.min(frame, reach), [0, reach], [0.4, 1], { easing: (t) => 1 - (1 - t) ** 1.7 });
  return (total - gap) * near + gap * cubicBezier(...move.motion.enterCurve)(progress(frame, plugAt - CLICK, plugAt));
}

/** Frames the hand takes to go up, how long it points and the way back. */
const HAND = { go: 10, stay: 26, back: 12 } as const;

/** The person points at the outlet when it is on. The aim is past its left side, so the arm goes beside the face and not over it. */
export function personReach(frame: number, cues: RoomCues): { at: V3; amount: number } {
  const start = cues.done - HAND.go;
  const end = cues.done + HAND.stay;
  return { at: [OUTLET_AT.x - 120, OUTLET.d, -OUTLET_AT.y - OUTLET.h - 40], amount: interpolate(frame, [start, cues.done, end, end + HAND.back], [0, 1, 1, 0], { easing: Easing.inOut(Easing.sine) }) };
}

const turnAt = (way: readonly Pt[], length: number) => {
  // The plug turns with the cable, along the elbow and not at once.
  const half = 34;
  const [a, b] = [pointOnPolyline(way, length - half).angle, pointOnPolyline(way, length + half).angle];
  // To the left is 0 for the plug and half a turn for the way.
  const from = (angle: number) => (((angle * 180) / Math.PI + 360) % 360) - 180;
  return (from(a) + from(b)) / 2;
};

export interface Lamp {
  layout: Layout;
  frame: number;
  cues: RoomCues;
  label: { text: string; size: number };
  accent: string;
  tip: string;
}

export function roomBodies(move: Move, { layout, frame, cues, label, accent, tip }: Lamp): Body[] {
  const between = (from: number, to: number) => progress(frame, from, to);
  const { way } = layout;
  const total = polylineLength(way);
  const length = laidLength(move, layout, frame, cues.plug);
  const laid = stretch(way, 0, length);
  const head = laid[laid.length - 1];
  const insidePort = Math.max(0, length - (total - PLUG.metal));
  const done = frame >= cues.done;

  const lit = frame <= cues.signal ? 0 : between(cues.signal, cues.done) * (length + CABLE.tip);
  const line = join('cabo', cable(WALL, laid, lit, cableLook(accent, tip)), plug(WALL, head, turnAt(way, length), insidePort, accent));
  const top = -RACK_AT.top;

  const out = progress(frame, cues.tag - 10, cues.tag);
  return [
    ...(layout.spool ? [spool(302, 60, -FLOOR, 118)] : []),
    rack([RACK_AT.x, RACK_SIZE.d, top], -FLOOR, { on: Math.floor(between(cues.link, cues.link + 20) * 10), fed: frame >= cues.signal, frame }, accent, LIGHT, []),
    outlet(OUTLET_AT, done, accent),
    line,
    ...(out > 0 ? [tag(WALL, TAG_AT, cubicBezier(...move.motion.enterCurve)(out), { ...label, prop: '/label' })] : []),
  ];
}

/** A groove of the wall, with its dark side and its light side. */
function groove(points: readonly (readonly [number, number])[], width: number, wall: string): Mark[] {
  const shape = (by: number, w: number, fill: string): Mark => ({ kind: 'line', points: points.map(([x, y]) => ({ x: x + by, y })), color: fill, width: w });
  return [shape(3, width + 5, mix(wall, '#FFFFFF', 0.14)), shape(0, width, mix(wall, '#000000', 0.24)), shape(-width / 2 + 3, 5, mix(wall, '#000000', 0.42))];
}

export function roomPlaces(ground: string, shadow: string): Place[] {
  const floor = mix(ground, '#FFFFFF', 0.16);
  const seam = mix(floor, '#000000', 0.22);
  const [far, deep] = [2600, 1180];
  return [
    {
      plane: WALL,
      area: [[-far, -1900], [far, -1900], [far, FLOOR], [-far, FLOOR]].map(([x, y]) => ({ x, y })),
      fill: ground,
      shadow,
      marks: [
        ...groove([[-250, -1900], [-250, -690], [-1500, 560]], 46, ground),
        ...groove([[330, -1900], [330, -330], [1500, 840]], 34, ground),
        rect(-far, FLOOR - 58, far * 2, 58, mix(ground, '#000000', 0.34)),
        rect(-far, FLOOR - 62, far * 2, 5, mix(ground, '#FFFFFF', 0.2)),
      ],
    },
    {
      plane: lying([0, 0, -FLOOR]),
      area: [[-far, 0], [far, 0], [far, deep], [-far, deep]].map(([x, y]) => ({ x, y })),
      fill: floor,
      shadow: mix(shadow, ground, 0.25),
      marks: [...times(17, (i) => rect(-far + i * 310, 0, 6, deep, seam)), ...times(4, (i) => rect(-far, 150 + i * 310, far * 2, 6, seam))],
    },
  ];
}
