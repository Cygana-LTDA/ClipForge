/** The room of the IRISAC: dark, with a pink counter in a curve and everything round around it (pure). */
import { door, doorway, paintOf, plant, windowOf } from '../objects/furniture.ts';
import { BELL, bell, clock, counter, onArc, shell, SIGN, sign, type Arc } from '../objects/devices.ts';
import type { Light } from '../perspective/body.ts';
import { disc, rect, times, type Mark } from '../perspective/marks.ts';
import { inShot, roomPlaces, wallPlane, type Furnished, type RoomLook, type RoomSize } from '../perspective/room.ts';
import { mix } from '../perspective/solid.ts';
import { doneAt, LENS, nameOf, on, plain, type Room, type Shots } from './visit.ts';

const ROOM: RoomSize = { left: -1300, right: 1300, back: -1050, front: 1400, floor: -620, ceiling: 900 };
const LIGHT: Light = [0.24, -0.36, -1];
const DOOR = { x: 300, w: 430, h: 1070 } as const;
const ENTERS = { x: ROOM.left + DOOR.x + DOOR.w / 2, y: ROOM.back + 24 } as const;
/** The person goes round the end of the counter and stands inside of its curve. */
const CENTER = { x: 40, y: -420 } as const;
const COUNTER: Arc = { r: 330, thick: 170, from: -76, to: 76, h: 390 };
const STANDS = { x: -20, y: -216 } as const;
const TOP = ROOM.floor + COUNTER.h;
const RING = COUNTER.r + COUNTER.thick / 2;
const BELL_AT = onArc(CENTER, RING - 30, 15);
const CARD = onArc(CENTER, RING, 42);

const SHOTS: Shots = {
  door: [
    { ...LENS, target: { x: -460, y: -480 }, distance: 2300, pitch: 83, yaw: 16 },
    { ...LENS, target: { x: -360, y: -400 }, distance: 2130, pitch: 83, yaw: 10 },
  ],
  walk: [
    { ...LENS, target: { x: -330, y: -480 }, distance: 1950, pitch: 85, yaw: -50 },
    { ...LENS, target: { x: -110, y: -260 }, distance: 1850, pitch: 85, yaw: -42 },
  ],
  half: [
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 100, y: -130 }, distance: 1250, pitch: 81, yaw: -3 },
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 100, y: -130 }, distance: 1160, pitch: 81, yaw: 3 },
  ],
  opposite: [
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: 0, y: -170 }, distance: 1420, pitch: 83, yaw: 140 },
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: -10, y: -170 }, distance: 1330, pitch: 83, yaw: 133 },
  ],
  detail: [
    { ...LENS, screen: { x: 540, y: 660 }, target: { x: 215, y: -70 }, distance: 930, pitch: 68, yaw: 22 },
    { ...LENS, screen: { x: 540, y: 660 }, target: { x: 215, y: -70 }, distance: 860, pitch: 69, yaw: 14 },
  ],
};

const at: Room['at'] = (_move, camera, { shot, frame, cues, label, ground, accent }) => {
  const wall = mix(ground, '#FFFFFF', 0.13);
  const look: RoomLook = { wall, floor: mix(ground, '#FFFFFF', 0.2), ceiling: mix(ground, '#FFFFFF', 0.05), trim: mix(ground, '#FFFFFF', 0.3), shadow: '#050505' };
  const down = -ROOM.floor;
  const done = doneAt(cues, frame);
  const [white, steel, pink] = [paintOf('#F5F5F7'), paintOf('#9C9CA2'), paintOf(accent)];
  const hill = (x: number, r: number, by: number): Mark => disc(x, down, r, mix(wall, '#FFFFFF', by));
  const window = windowOf('janela', wallPlane(ROOM, 'front'), { x: 1500, y: -440, w: 840, h: 600 }, { frame: white, sky: '#4A4F5C', far: '#23262D' });
  const card = sign('placa', { ...CARD, z: TOP, turn: -8 }, { card: white, ink: '#0A0A0A', on: accent, off: '#C9C9CE', r: 26 }, nameOf(label, done), done);
  // Down with the hand and up again.
  const press = Math.max(0, 1 - Math.abs(frame - cues.show - 2) / 4);
  const floorAt = (x: number, y: number, turn = 0) => ({ x, y, z: ROOM.floor, turn });
  const chairs = [[-560, 1170], [-300, 1170], [-40, 1170]] as const;
  const pieces: Furnished[] = [
    ...on(door(wallPlane(ROOM, 'back'), DOOR, down, 98, { frame: paintOf('#5A5A60'), leaf: paintOf('#3C3C41'), handle: '#F5F5F7' }), 'back'),
    ...on([clock('relógio', wallPlane(ROOM, 'back'), { x: 1720, y: -250 }, 130, { rim: white, face: '#FFFFFF', hand: accent }, 10, 8 + frame / 1800)], 'back'),
    ...on(window.bodies, 'front'),
    ...on(counter('balcão', { ...CENTER, z: ROOM.floor }, COUNTER, { front: accent, top: white, foot: '#1B1B1D' })),
    ...on(bell('campainha', { ...BELL_AT, z: TOP }, { base: steel, dome: pink }, press)),
    ...on(shot === 'half' || shot === 'detail' ? card : card.map((body) => plain(body))),
    ...chairs.flatMap(([x, y], i) => on(shell(`cadeira ${i}`, floorAt(x, y, 180), { shell: white, leg: steel }))),
    ...on(plant('planta', floorAt(980, -780), 1.45, { pot: white, leaf: '#4C6B50' }, camera)),
    ...on(plant('planta 2', floorAt(-1010, 1040), 1.1, { pot: white, leaf: '#4C6B50' }, camera), 'front'),
  ];
  const [cx, cy] = [CENTER.x - ROOM.left, CENTER.y - ROOM.back];
  const floor = [disc(cx, cy, 1060, mix(look.floor, '#FFFFFF', 0.06)), disc(cx, cy, 800, mix(look.floor, '#FFFFFF', 0.13))];
  const walls = { back: [hill(1900, 1150, 0.05), hill(1900, 820, 0.1), ...doorway(DOOR, down, '#3A3A3E')], left: [hill(700, 900, 0.05)], right: [hill(1500, 1000, 0.05), hill(1500, 640, 0.1)], front: [hill(700, 1000, 0.05), hill(700, 640, 0.1), ...window.marks] };
  return { places: roomPlaces(ROOM, look, { walls, floor, ceiling: [...times(2, (i) => disc(cx, cy, 760 - i * 60, i ? look.ceiling : mix(ground, '#FFFFFF', 0.3))), rect(0, 0, 0, 0, look.ceiling)] }, camera), bodies: inShot(ROOM, pieces, camera) };
};

/** Version 2: the camera goes to the right, so the card is off the edge of the screen from the first frame of each shot. */
const SHOTS_V2: Shots = {
  ...SHOTS,
  half: [
    { ...SHOTS.half[0], target: { x: 192, y: -130 }, distance: 1330 },
    { ...SHOTS.half[1], target: { x: 185, y: -130 }, distance: 1290 },
  ],
  detail: [
    { ...SHOTS.detail[0], target: { x: 268, y: -70 } },
    { ...SHOTS.detail[1], target: { x: 268, y: -70 } },
  ],
};

export const receptionRoom: Room = {
  visit: {
    size: ROOM,
    wide: 280,
    height: 900,
    enters: ENTERS,
    stands: STANDS,
    via: { x: -330, y: -760 },
    faces: { enters: 10, half: 24, opposite: 118 },
    subject: [BELL_AT.x, BELL_AT.y, TOP + 40],
    hand: [BELL_AT.x, BELL_AT.y, TOP + BELL.top + 6],
    shots: SHOTS,
  },
  light: LIGHT,
  shadow: '#0C0C0C',
  label: { w: SIGN.label.w, size: 42 },
  at,
};

export const receptionRoomV2: Room = { ...receptionRoom, visit: { ...receptionRoom.visit, shots: SHOTS_V2 } };
