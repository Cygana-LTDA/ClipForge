/** The room of the Lotus Squad: a dark meeting room, with the folder of a case on the table (pure). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { chair, door, doorway, paintOf, panel, pendant, plant, shelf, SHELF, table, windowOf, type ShelfItem } from '../objects/furniture.ts';
import { ARMS, FOLDER, folder, FOLDER_TOP } from '../objects/meeting.ts';
import type { Light } from '../perspective/body.ts';
import { line, rect, times, type Mark } from '../perspective/marks.ts';
import { inShot, roomPlaces, wallPlane, type Furnished, type RoomLook, type RoomSize } from '../perspective/room.ts';
import { mix } from '../perspective/solid.ts';
import { doneAt, LENS, nameOf, on, plain, tiles, type Room, type Shots } from './visit.ts';

const ROOM: RoomSize = { left: -1300, right: 1300, back: -1000, front: 1250, floor: -620, ceiling: 900 };
const TABLE = { x: 330, y: 60, w: 900, d: 470, h: 372 } as const;
const TOP = ROOM.floor + TABLE.h;
/** Light of the ceiling, a little from the left and the front. */
const LIGHT: Light = [0.26, -0.4, -1];

const DOOR = { x: 320, w: 430, h: 1070 } as const;
/** The middle of the door, and the end of the table where the person stops. */
const ENTERS = { x: ROOM.left + DOOR.x + DOOR.w / 2, y: ROOM.back + 24 } as const;
const STANDS = { x: -310, y: 50 } as const;
const CASE = { x: 60, y: 130 } as const;
/** The folder was drawn for a table seen from above: here it has the size of a real one, and a little more to be read. */
const CASE_SIZE = 0.74;
const CASE_TOP = TOP + FOLDER_TOP * CASE_SIZE;

// Cameras ------------------------------------------------------------------------------------------------------------

const SHOTS: Shots = {
  door: [
    { ...LENS, target: { x: -560, y: -420 }, distance: 2300, pitch: 84, yaw: 24 },
    { ...LENS, target: { x: -470, y: -260 }, distance: 2150, pitch: 84, yaw: 20 },
  ],
  walk: [
    { ...LENS, target: { x: -330, y: -260 }, distance: 1980, pitch: 85, yaw: -62 },
    { ...LENS, target: { x: -120, y: 60 }, distance: 1900, pitch: 85, yaw: -56 },
  ],
  half: [
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: -96, y: 90 }, distance: 1150, pitch: 84, yaw: 4 },
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: -96, y: 90 }, distance: 1080, pitch: 84, yaw: 0 },
  ],
  opposite: [
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: -130, y: 40 }, distance: 1500, pitch: 83, yaw: 128 },
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: -140, y: 40 }, distance: 1410, pitch: 83, yaw: 122 },
  ],
  detail: [
    { ...LENS, screen: { x: 540, y: 850 }, target: { x: CASE.x, y: CASE.y - 60 }, distance: 1080, pitch: 38, yaw: 9 },
    { ...LENS, screen: { x: 540, y: 850 }, target: { x: CASE.x, y: CASE.y - 60 }, distance: 1010, pitch: 40, yaw: 3 },
  ],
};
// The room -----------------------------------------------------------------------------------------------------------

/** Everything here is the black, the gray and the red of the Lotus Squad; another brand gives its own. */
function lookOf(ground: string): RoomLook {
  return { wall: mix(ground, '#FFFFFF', 0.2), floor: mix(ground, '#FFFFFF', 0.24), ceiling: mix(ground, '#FFFFFF', 0.08), trim: mix(ground, '#FFFFFF', 0.34), shadow: '#050505' };
}

const wallMarks = (look: RoomLook, accent: string, window: readonly Mark[]) => {
  const { wall } = look;
  const down = -ROOM.floor;
  // Facets of the diamond of the brand, as low relief.
  const facet = (points: readonly (readonly [number, number])[], by: number): Mark => ({ kind: 'area', points: points.map(([x, y]) => ({ x, y })), fill: by > 0 ? mix(wall, '#FFFFFF', by) : mix(wall, '#000000', -by) });
  const strip = (long: number): Mark[] => [rect(0, -524, long, 9, accent), rect(0, -515, long, 3, mix(accent, '#000000', 0.45))];
  return {
    back: [facet([[1100, -900], [1700, -900], [1380, -40]], 0.045), facet([[1700, -900], [2600, -900], [2600, -300], [1380, -40]], 0.02), facet([[1380, -40], [2600, -300], [2600, down], [1900, down]], -0.12), facet([[1380, -40], [1900, down], [980, down]], -0.05), ...strip(2600), ...doorway(DOOR, down, wall)],
    right: [facet([[0, -900], [700, -900], [0, 100]], 0.04), facet([[1500, -900], [2250, -900], [2250, 200]], -0.08), ...strip(2250)],
    left: [...strip(2250), ...window],
    front: [facet([[0, -900], [900, -900], [520, down], [0, down]], 0.03), facet([[1700, -900], [2600, -900], [2600, down], [2200, down]], -0.1), ...strip(2600)],
  };
};

function floorMarks(look: RoomLook, accent: string): Mark[] {
  const seam = mix(look.floor, '#000000', 0.2);
  const rug = { x: TABLE.x - ROOM.left - 740, y: TABLE.y - ROOM.back - 560, w: 1430, d: 1130 };
  const dark = mix(look.floor, '#000000', 0.42);
  // The window lays its two panes on the floor.
  const panes = [0, 1].map((i): Mark => ({ kind: 'area', points: [[170, 690 + i * 430], [860, 830 + i * 430], [860, 1220 + i * 430], [170, 1080 + i * 430]].map(([x, y]) => ({ x, y })), fill: '#FFFFFF17' }));
  return [...tiles(ROOM, seam), rect(rug.x, rug.y, rug.w, rug.d, dark, 20), rect(rug.x + 26, rug.y + 26, rug.w - 52, rug.d - 52, accent, 12), rect(rug.x + 34, rug.y + 34, rug.w - 68, rug.d - 68, dark, 10), ...panes];
}

const tick = (x: number, y: number, s: number): Mark => line([[x - s * 0.45, y + s * 0.02], [x - s * 0.1, y + s * 0.36], [x + s * 0.48, y - s * 0.34]], '#FFFFFF', 9);
/** The board on the right wall: one line for each arm of the Lotus, ticked with the ones of the folder. */
const boardMarks = (done: number, accent: string): Mark[] => times(4, (i) => {
  const y = 44 + i * 122;
  return [rect(48, y, 84, 84, i < done ? accent : '#3A3A3A', 12), ...(i < done ? [tick(90, y + 42, 56)] : [rect(57, y + 9, 66, 66, '#1B1B1B', 8)]), rect(170, y + 14, 300 - (i % 2) * 60, 20, '#DADADA', 8), rect(170, y + 50, 420 - (i % 3) * 70, 14, '#6E6E6E', 7)];
}).flat();

const at: Room['at'] = (move, camera, { shot, frame, cues, label, ground, accent }) => {
  const look = lookOf(ground);
  const down = -ROOM.floor;
  const done = doneAt(cues, frame);
  const out = cubicBezier(...move.motion.enterCurve)(interpolate(frame, [cues.show, cues.show + 14], [0, 1]));

  const window = windowOf('janela', wallPlane(ROOM, 'left'), { x: 640, y: -470, w: 1000, h: 660 }, { frame: paintOf('#4A4A4A'), sky: '#59606A', far: '#2A2E34' });
  const [cloth, metal, black, wood] = [paintOf('#3C3C40'), paintOf('#8A8C92'), paintOf('#232325'), paintOf('#343436')];
  const page = folder([CASE.x, CASE.y, TOP], -8, out, done, nameOf(label, done), accent, LIGHT, [], CASE_SIZE);
  const arms = ARMS.map(({ color }) => color ?? accent);
  const items: ShelfItem[] = [
    ...times(4, (i): ShelfItem => ({ shelf: 3, x: -216 + i * 144, w: 104, h: 128, look: paintOf(arms[i]) })),
    { shelf: 2, x: -170, w: 180, h: 96, look: paintOf('#5A5A5E') }, { shelf: 2, x: 120, w: 60, h: 150, look: paintOf(accent) }, { shelf: 2, x: 190, w: 50, h: 170, look: paintOf('#D8D8DA') },
    { shelf: 1, x: 0, w: 380, h: 120, look: paintOf('#2A2A2D') }, { shelf: 0, x: -140, w: 240, h: 150, look: paintOf('#747478') }, { shelf: 0, x: 150, w: 200, h: 120, look: paintOf('#4A4A4E') },
  ];
  const floorAt = (x: number, y: number, turn = 0) => ({ x, y, z: ROOM.floor, turn });
  const pieces: Furnished[] = [
    ...on(door(wallPlane(ROOM, 'back'), DOOR, down, 98, { frame: paintOf('#55555A'), leaf: paintOf('#3A3A3E'), handle: '#C9CCD2' }), 'back'),
    ...on(window.bodies, 'left'),
    ...on([panel('quadro', wallPlane(ROOM, 'right'), { x: 560, y: -430, w: 760, h: 540 }, 22, black, boardMarks(done, accent))], 'right'),
    ...on(shelf('estante', floorAt(-430, ROOM.front - SHELF.d / 2 - 4, 180), wood, items), 'front'),
    ...on(plant('planta', floorAt(890, -640), 1.4, { pot: paintOf('#D6D6D8'), leaf: '#4C6B50' }, camera)),
    ...on(plant('planta 2', floorAt(-1060, 960), 1.2, { pot: paintOf(accent), leaf: '#4C6B50' }, camera), 'left'),
    ...on(table(floorAt(TABLE.x, TABLE.y), TABLE, { top: paintOf('#1D1D1F'), leg: paintOf('#2B2B2E'), edge: accent })),
    ...on([shot === 'half' || shot === 'detail' ? page : plain(page)]),
    ...on(chair('cadeira 1', floorAt(330, -330), { cloth, metal })),
    ...on(chair('cadeira 2', floorAt(660, 470, 172), { cloth, metal })),
    ...on(chair('cadeira 3', floorAt(1000, 60, 90), { cloth, metal })),
    ...on(pendant('luminária', { x: TABLE.x + 320, y: TABLE.y - 40, z: 330 }, ROOM.ceiling, { shade: paintOf(accent), light: '#FFF4E4' })),
  ];
  const places = roomPlaces(ROOM, look, { walls: wallMarks(look, accent, window.marks), floor: floorMarks(look, accent), ceiling: times(3, (i) => rect(0, 380 + i * 740, ROOM.right - ROOM.left, 34, mix(look.ceiling, '#FFFFFF', 0.2))) }, camera);
  return { places, bodies: inShot(ROOM, pieces, camera) };
};

export const teamRoom: Room = {
  visit: {
    size: ROOM,
    height: 900,
    enters: ENTERS,
    stands: STANDS,
    via: { x: ENTERS.x + 60, y: -160 },
    subject: [CASE.x - 40, CASE.y, CASE_TOP],
    hand: [CASE.x - 120, CASE.y + 20, CASE_TOP + 10],
    shots: SHOTS,
  },
  light: LIGHT,
  shadow: '#0C0C0C',
  label: { w: FOLDER.label.w * 0.78, size: 54 },
  at,
};

/** Version 2: only in `detail` is the folder seen from above enough for its name to be read. */
export const teamRoomV2: Room = {
  ...teamRoom,
  at: (move, camera, now) => {
    const { places, bodies } = at(move, camera, now);
    return { places, bodies: now.shot === 'detail' ? bodies : bodies.map((body) => (body.id === 'pasta' ? plain(body) : body)) };
  },
};
