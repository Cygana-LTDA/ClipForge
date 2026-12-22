/** The room of Shiva Labs: a light workshop with a high bench, tools upright on the wall and the open notebook (pure). */
import { door, doorway, paintOf, panel, shelf, SHELF, table, windowOf, type ShelfItem } from '../objects/furniture.ts';
import { flask, openNotebook, SIGN, sign } from '../objects/devices.ts';
import { box, disk, join, lying, type Light } from '../perspective/body.ts';
import { line, rect, times, type Mark } from '../perspective/marks.ts';
import { inShot, roomPlaces, wallPlane, type Furnished, type RoomLook, type RoomSize } from '../perspective/room.ts';
import { mix } from '../perspective/solid.ts';
import { doneAt, LENS, nameOf, on, plain, tiles, type Room, type Shots } from './visit.ts';

const ROOM: RoomSize = { left: -1300, right: 1300, back: -760, front: 1250, floor: -620, ceiling: 900 };
const BENCH = { x: 460, y: 60, w: 1180, d: 520, h: 440 } as const;
const TOP = ROOM.floor + BENCH.h;
const LIGHT: Light = [0.24, -0.22, -1];
/** On the left wall, whose px go from the front to the back. */
const DOOR = { x: 1190, w: 430, h: 1070 } as const;
const ENTERS = { x: ROOM.left + 24, y: ROOM.front - DOOR.x - DOOR.w / 2 } as const;
const STANDS = { x: -310, y: 50 } as const;
const PC = { x: 90, y: 150 } as const;
const CARD = { x: 20, y: -60 } as const;

const SHOTS: Shots = {
  door: [
    { ...LENS, target: { x: -620, y: -120 }, distance: 1900, pitch: 84, yaw: 52 },
    { ...LENS, target: { x: -540, y: -80 }, distance: 1780, pitch: 84, yaw: 45 },
  ],
  walk: [
    { ...LENS, target: { x: -560, y: -120 }, distance: 1880, pitch: 85, yaw: -8 },
    { ...LENS, target: { x: -170, y: -40 }, distance: 1780, pitch: 85, yaw: 0 },
  ],
  half: [
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: -90, y: 60 }, distance: 1210, pitch: 83, yaw: 16 },
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: -90, y: 60 }, distance: 1130, pitch: 83, yaw: 11 },
  ],
  opposite: [
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: -130, y: 40 }, distance: 1480, pitch: 82, yaw: 142 },
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: -140, y: 40 }, distance: 1390, pitch: 82, yaw: 136 },
  ],
  detail: [
    { ...LENS, screen: { x: 540, y: 830 }, target: { x: PC.x - 10, y: PC.y - 100 }, distance: 1030, pitch: 44, yaw: -14 },
    { ...LENS, screen: { x: 540, y: 830 }, target: { x: PC.x - 10, y: PC.y - 100 }, distance: 960, pitch: 46, yaw: -7 },
  ],
};

/** Tools standing on their board, each one with its shadow drawn behind it. */
const tools = (accent: string): Mark[] => {
  const driver = (x: number, handle: string): Mark[] => [rect(x, 60, 40, 150, handle, 12), rect(x + 14, 210, 12, 150, '#B9BBC0'), rect(x + 10, 350, 20, 26, '#8E9096')];
  const tweezers = (x: number): Mark[] => [{ kind: 'area', points: [[x, 60], [x + 34, 60], [x + 22, 340], [x + 17, 380], [x + 12, 340]].map(([a, b]) => ({ x: a, y: b })), fill: '#D9DADD' }, { kind: 'area', points: [[x + 14, 100], [x + 20, 100], [x + 18, 330], [x + 16, 330]].map(([a, b]) => ({ x: a, y: b })), fill: '#1B1B1B' }];
  const brush = (x: number): Mark[] => [rect(x, 60, 26, 190, '#C9A26B', 8), rect(x - 6, 250, 38, 34, '#B9BBC0'), rect(x - 6, 284, 38, 84, '#F2F2F2')];
  return [...times(6, (i) => rect(0, 40 + i * 78, 980, 3, '#2E2E30')), ...driver(70, '#F2F2F2'), ...driver(170, accent), ...driver(270, '#F2F2F2'), ...tweezers(380), ...tweezers(470), ...brush(580), ...brush(670), rect(780, 70, 130, 210, '#F2F2F2', 10), rect(796, 88, 98, 60, '#1B1B1B', 4), rect(824, 176, 42, 42, accent, 20), line([[810, 280], [810, 370]], accent, 9), line([[880, 280], [880, 370]], '#B9BBC0', 9)];
};

const at: Room['at'] = (_move, camera, { shot, frame, cues, label, ground, accent }) => {
  const look: RoomLook = { wall: ground, floor: '#BDBDC0', ceiling: '#F1F1F1', trim: '#1B1B1B', shadow: '#3A3A3A' };
  const down = -ROOM.floor;
  const done = doneAt(cues, frame);
  const [white, steel, black, pale] = [paintOf('#F1F1F2'), paintOf('#8F9197'), paintOf('#1F1F21'), paintOf('#CFCFCF')];
  // Cuts at one slant: the mark of the brand, in relief on the wall.
  const slash = (x: number, w: number, fill: string): Mark => ({ kind: 'area', points: [[x + 420, -900], [x + 420 + w, -900], [x + w, down], [x, down]].map(([a, b]) => ({ x: a, y: b })), fill });
  const cuts = (x: number): Mark[] => [slash(x, 260, mix(ground, '#000000', 0.07)), slash(x + 320, 60, mix(ground, '#000000', 0.12)), slash(x + 420, 24, '#1B1B1B')];
  const window = windowOf('janela', wallPlane(ROOM, 'left'), { x: 200, y: -440, w: 860, h: 580 }, { frame: black, sky: '#F4F6F8', far: '#B9BEC6' });
  const card = sign('placa', { ...CARD, z: TOP, turn: -8 }, { card: black, ink: '#FFFFFF', on: accent, off: '#5A5A5E', cut: 12 }, nameOf(label, done), done);
  const jar = (row: number, x: number, h: number, hue: string): ShelfItem => ({ shelf: row, x, w: 96, h, look: paintOf(hue) });
  const items: ShelfItem[] = [...[-220, -80, 60, 200].map((x, i) => jar(3, x, 100 + (i % 2) * 40, ['#F1F1F2', '#2B2B2E', accent, '#F1F1F2'][i])), ...[-200, 0, 200].map((x, i) => jar(2, x, 120, ['#2B2B2E', '#F1F1F2', '#2B2B2E'][i])), { shelf: 1, x: 0, w: 460, h: 110, look: steel }, { shelf: 0, x: -120, w: 300, h: 150, look: black }, { shelf: 0, x: 180, w: 200, h: 120, look: white }];
  const floorAt = (x: number, y: number, turn = 0) => ({ x, y, z: ROOM.floor, turn });
  const bench = lying([0, 0, TOP]);
  const glass = [['frasco 1', 470, -120, 1.5, '#E4C531'], ['frasco 2', 600, -70, 1.15, accent], ['frasco 3', 720, -130, 1.7, '#5D93B8']] as const;
  const pieces: Furnished[] = [
    ...on(door(wallPlane(ROOM, 'left'), DOOR, down, 98, { frame: black, leaf: paintOf('#C6C6CA'), handle: '#1B1B1B' }), 'left'),
    ...on(window.bodies, 'left'),
    ...on([panel('ferramentas', wallPlane(ROOM, 'back'), { x: 1290, y: -390, w: 980, h: 440 }, 24, black, tools(accent))], 'back'),
    ...on(shelf('estante', floorAt(ROOM.right - SHELF.d / 2 - 4, -40, 90), pale, items), 'right'),
    ...on(shelf('estante 2', floorAt(120, ROOM.front - SHELF.d / 2 - 4, 180), pale, items), 'front'),
    ...on(table(floorAt(BENCH.x, BENCH.y), BENCH, { top: pale, leg: black, edge: '#1B1B1B' })),
    // The dark mat under the piece.
    ...on([join('manta', box(bench, { x: PC.x - 215, y: PC.y - 140, w: 430, h: 284, r: 10 }, 5, paintOf('#26262A')))]),
    ...on(openNotebook('notebook', { ...PC, z: TOP + 5, turn: -9 }, done, accent, frame * 26)),
    ...on(shot === 'half' || shot === 'detail' ? card : card.map((body) => plain(body, '#F1F1F2'))),
    ...glass.flatMap(([id, x, y, size, liquid]) => on(flask(id, { x, y, z: TOP }, size, liquid))),
    ...on([join('banco', disk(lying([330, 470, ROOM.floor]), { x: 0, y: 0 }, 96, 14, steel), disk(lying([330, 470, ROOM.floor]), { x: 0, y: 0 }, 15, 250, steel, 14), disk(lying([330, 470, ROOM.floor]), { x: 0, y: 0 }, 104, 34, black, 264))]),
  ];
  const wall = { back: cuts(520), left: [...window.marks, ...doorway(DOOR, down, '#9A9A9E')], right: cuts(1300), front: cuts(1500) };
  return { places: roomPlaces(ROOM, look, { walls: wall, floor: tiles(ROOM, mix(look.floor, '#000000', 0.1)), ceiling: times(2, (i) => rect(500, 420 + i * 760, 1600, 90, '#FFFFFF')) }, camera), bodies: inShot(ROOM, pieces, camera) };
};

export const labRoom: Room = {
  visit: {
    size: ROOM,
    height: 900,
    enters: ENTERS,
    stands: STANDS,
    via: { x: -700, y: ENTERS.y + 20 },
    faces: { enters: 82, half: 52, opposite: 106 },
    subject: [PC.x - 40, PC.y, TOP + 20],
    hand: [PC.x - 130, PC.y - 10, TOP + 40],
    shots: SHOTS,
  },
  light: LIGHT,
  shadow: '#77777B',
  label: { w: SIGN.label.w, size: 42 },
  at,
};
