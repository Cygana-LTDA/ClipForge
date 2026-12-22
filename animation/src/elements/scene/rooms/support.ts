/** The room of Pixel: red walls, white furniture, everything at 90°, with the backup drive on the desk (pure). */
import { chair, door, doorway, paintOf, panel, plant, shelf, SHELF, table, windowOf, type ShelfItem } from '../objects/furniture.ts';
import { DRIVE, drive, laptop } from '../objects/devices.ts';
import { box, join, lying, type Light } from '../perspective/body.ts';
import { rect, times, type Mark } from '../perspective/marks.ts';
import { inShot, roomPlaces, wallPlane, type Furnished, type RoomLook, type RoomSize } from '../perspective/room.ts';
import { mix } from '../perspective/solid.ts';
import { doneAt, LENS, nameOf, on, plain, tiles, type Room, type Shots } from './visit.ts';

const ROOM: RoomSize = { left: -1250, right: 1300, back: -1000, front: 1250, floor: -620, ceiling: 900 };
const DESK = { x: -360, y: 60, w: 960, d: 470, h: 390 } as const;
const TOP = ROOM.floor + DESK.h;
const LIGHT: Light = [0.26, -0.4, -1];
const DOOR = { x: 1790, w: 430, h: 1070 } as const;
const ENTERS = { x: ROOM.left + DOOR.x + DOOR.w / 2, y: ROOM.back + 24 } as const;
const STANDS = { x: 310, y: 50 } as const;
const HD = { x: -34, y: 110 } as const;
const PC = { x: -330, y: 70 } as const;

const SHOTS: Shots = {
  door: [
    { ...LENS, target: { x: 560, y: -420 }, distance: 2300, pitch: 84, yaw: -26 },
    { ...LENS, target: { x: 470, y: -260 }, distance: 2150, pitch: 84, yaw: -21 },
  ],
  walk: [
    { ...LENS, target: { x: 330, y: -260 }, distance: 1980, pitch: 85, yaw: 58 },
    { ...LENS, target: { x: 120, y: 60 }, distance: 1900, pitch: 85, yaw: 51 },
  ],
  half: [
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 90, y: 90 }, distance: 1190, pitch: 84, yaw: -6 },
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 90, y: 90 }, distance: 1110, pitch: 84, yaw: -1 },
  ],
  opposite: [
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: 130, y: 40 }, distance: 1500, pitch: 83, yaw: -128 },
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: 140, y: 40 }, distance: 1410, pitch: 83, yaw: -121 },
  ],
  detail: [
    { ...LENS, screen: { x: 540, y: 640 }, target: { x: HD.x - 26, y: HD.y }, distance: 900, pitch: 68, yaw: 20 },
    { ...LENS, screen: { x: 540, y: 640 }, target: { x: HD.x - 26, y: HD.y }, distance: 830, pitch: 70, yaw: 12 },
  ],
};

/** Keyboards, mice and a headset on the board of the wall, all of them square to it. */
const kit = (white: string, dark: string, board: string): Mark[] => {
  const keyboard = (x: number, y: number, body: string, key: string): Mark[] => [rect(x, y, 360, 126, body, 12), ...times(4, (r) => times(12, (i) => rect(x + 14 + i * 28, y + 13 + r * 26, 23, 21, key, 4))).flat()];
  const mouse = (x: number, y: number, body: string): Mark[] => [rect(x, y, 74, 118, body, 18), rect(x + 32, y + 18, 10, 30, '#8A8A8A', 5)];
  return [
    ...times(9, (r) => times(17, (i) => rect(34 + i * 50, 34 + r * 58, 7, 7, '#4C4C52', 3))).flat(),
    ...keyboard(60, 60, dark, '#3D3D3D'), ...keyboard(60, 226, white, '#D2D2D6'), rect(60, 226, 360, 4, '#B4B4B8'), ...mouse(480, 66, dark), ...mouse(590, 66, '#AC151F'),
    rect(480, 226, 184, 126, dark, 18), rect(500, 246, 144, 126, board, 14), rect(470, 310, 44, 76, '#AC151F', 14), rect(630, 310, 44, 76, '#AC151F', 14),
    ...times(4, (i) => [rect(60 + i * 92, 400, 72, 72, i === 1 ? '#AC151F' : dark, 12), rect(74 + i * 92, 416, 44, 8, '#F2F2F4', 3), rect(74 + i * 92, 432, 28, 8, '#9A9A9E', 3)]).flat(),
  ];
};

const at: Room['at'] = (_move, camera, { shot, frame, cues, label, ground, accent }) => {
  const look: RoomLook = { wall: ground, floor: '#C9C9CC', ceiling: mix(ground, '#000000', 0.2), trim: '#F2F2F4', shadow: '#16161A' };
  const down = -ROOM.floor;
  const done = doneAt(cues, frame);
  const [white, soft, dark, steel] = [paintOf('#F4F4F6'), paintOf('#DADADE'), paintOf('#26262A'), paintOf('#9A9CA2')];
  // Big square panels, as the joints of the red surface of the brand.
  const joints = (long: number): Mark[] => [...times(Math.floor(long / 432), (i) => rect(432 + i * 432 - 3, -900, 6, 900 + down, mix(ground, '#000000', 0.16))), ...times(3, (i) => rect(0, -620 + i * 432, long, 6, mix(ground, '#000000', 0.16)))];
  const window = windowOf('janela', wallPlane(ROOM, 'right'), { x: 700, y: -440, w: 900, h: 600 }, { frame: white, sky: '#DADDE2', far: '#A9ADB5' });
  const hd = drive('hd', { ...HD, z: TOP, turn: 0 }, { shell: white, dock: dark, on: accent }, nameOf(label, done), done);
  const files = times(4, (i): Mark[] => [rect(26 + i * 54, 34, 42, 50, i < done ? '#F4F4F6' : '#4A4A4E', 5), rect(33 + i * 54, 46, 24, 5, i < done ? accent : '#77777B', 2), rect(33 + i * 54, 56, 16, 5, i < done ? accent : '#77777B', 2)]).flat();
  const bar = [rect(26, 108, 204, 14, '#4A4A4E', 7), ...(done ? [rect(26, 108, 51 * done, 14, '#F4F4F6', 7)] : [])];
  const boxes = (row: number, hues: readonly string[]): ShelfItem[] => hues.map((hue, i) => ({ shelf: row, x: -210 + i * 140, w: 116, h: 132, look: paintOf(hue) }));
  const items: ShelfItem[] = [...boxes(3, ['#F4F4F6', accent, '#F4F4F6', '#26262A']), ...boxes(2, ['#26262A', '#26262A', '#F4F4F6', accent]), ...boxes(1, ['#F4F4F6', '#F4F4F6', '#26262A', '#F4F4F6']), { shelf: 0, x: -130, w: 270, h: 140, look: dark }, { shelf: 0, x: 170, w: 210, h: 140, look: steel }];
  const floorAt = (x: number, y: number, turn = 0) => ({ x, y, z: ROOM.floor, turn });
  const deskPlane = lying([0, 0, TOP]);
  const pieces: Furnished[] = [
    ...on(door(wallPlane(ROOM, 'back'), DOOR, down, 98, { frame: white, leaf: soft, handle: '#26262A' }), 'back'),
    ...on([panel('painel', wallPlane(ROOM, 'back'), { x: 300, y: -430, w: 900, h: 540 }, 22, dark, kit('#F2F2F4', '#4A4A50', '#26262A'))], 'back'),
    ...on(window.bodies, 'right'),
    ...on(shelf('estante', floorAt(ROOM.left + SHELF.d / 2 + 4, -300, -90), paintOf('#E6E6EA'), items), 'left'),
    ...on(shelf('estante 2', floorAt(420, ROOM.front - SHELF.d / 2 - 4, 180), paintOf('#E6E6EA'), items), 'front'),
    ...on(plant('planta', floorAt(-770, -690), 1.1, { pot: paintOf('#26262A'), leaf: '#3F6B4A' }, camera)),
    ...on(table(floorAt(DESK.x, DESK.y), DESK, { top: white, leg: soft, edge: '#26262A' })),
    ...on(laptop('notebook', { ...PC, z: TOP, turn: 0 }, { shell: dark, screen: '#17171A' }, [...files, ...bar])),
    // The cable: short and straight, between the two.
    ...on([join('cabo', box(deskPlane, { x: PC.x + 130, y: HD.y - 4, w: HD.x - 121 - PC.x - 130, h: 8 }, 7, dark), box(deskPlane, { x: PC.x + 130, y: HD.y - 9, w: 26, h: 18 }, 12, steel))]),
    ...on(shot === 'half' || shot === 'detail' ? hd : hd.map((body) => plain(body))),
    ...on([join('caneca', box(deskPlane, { x: -640, y: 130, w: 62, h: 62, r: 18 }, 74, paintOf(accent)))]),
    ...on(chair('cadeira', floorAt(-360, -330), { cloth: dark, metal: steel })),
    ...on(chair('cadeira 2', floorAt(-560, 480, 178), { cloth: dark, metal: steel })),
  ];
  const rug = { x: DESK.x - ROOM.left - 640, y: DESK.y - ROOM.back - 520, w: 1460, d: 1040 };
  const wall = { back: [...joints(2550), ...doorway(DOOR, down, '#5A5A5E')], right: [...joints(2250), ...window.marks], left: joints(2250), front: joints(2550) };
  const floor = [...tiles(ROOM, mix(look.floor, '#000000', 0.1)), rect(rug.x, rug.y, rug.w, rug.d, '#A3A3A8', 18), rect(rug.x + 24, rug.y + 24, rug.w - 48, rug.d - 48, accent, 8), rect(rug.x + 32, rug.y + 32, rug.w - 64, rug.d - 64, '#A3A3A8', 6)];
  return { places: roomPlaces(ROOM, look, { walls: wall, floor, ceiling: times(3, (i) => rect(300, 340 + i * 740, 1950, 60, mix(ground, '#FFFFFF', 0.14))) }, camera), bodies: inShot(ROOM, pieces, camera) };
};

export const supportRoom: Room = {
  visit: {
    size: ROOM,
    height: 900,
    enters: ENTERS,
    stands: STANDS,
    via: { x: ENTERS.x - 30, y: -160 },
    faces: { enters: -8, half: -50, opposite: -108 },
    subject: [HD.x, HD.y, TOP + 130],
    hand: [HD.x + DRIVE.w / 2 + 14, HD.y + 30, TOP + 170],
    shots: SHOTS,
  },
  light: LIGHT,
  shadow: '#0C0C0C',
  label: { w: DRIVE.label.w - 8, size: 40 },
  at,
};
