/** The room of AtomX: gray, with channels at 45° and a row of racks, and one red cable (pure). */
import { door, doorway, paintOf, panel } from '../objects/furniture.ts';
import { RACK, rack, reel, riser, type Unit } from '../objects/devices.ts';
import { box, join, type Light } from '../perspective/body.ts';
import { line, rect, times, type Mark } from '../perspective/marks.ts';
import { inShot, roomPlaces, wallPlane, type Furnished, type RoomLook, type RoomSize } from '../perspective/room.ts';
import { mix } from '../perspective/solid.ts';
import { band, doneAt, LENS, nameOf, on, plain, tiles, type Room, type Shots } from './visit.ts';

const ROOM: RoomSize = { left: -1250, right: 1250, back: -660, front: 1400, floor: -620, ceiling: 900 };
const LIGHT: Light = [0.2, -0.34, -1];
const DOOR = { x: 260, w: 430, h: 1070 } as const;
const ENTERS = { x: ROOM.left + DOOR.x + DOOR.w / 2, y: ROOM.back + 24 } as const;
const STANDS = { x: -130, y: 0 } as const;
const RACKS = { x: 250, y: -400, step: 352 } as const;
const FACE = RACKS.y + RACK.d / 2;
/** The switch is the unit at the height of the chest. */
const SWITCH = 4;
const SWITCH_Z = ROOM.floor + RACK.h - RACK.first - SWITCH * RACK.unit - 40;

const SHOTS: Shots = {
  door: [
    { ...LENS, target: { x: -480, y: -240 }, distance: 2250, pitch: 84, yaw: 14 },
    { ...LENS, target: { x: -400, y: -180 }, distance: 2080, pitch: 84, yaw: 19 },
  ],
  walk: [
    { ...LENS, target: { x: -260, y: -160 }, distance: 1950, pitch: 85, yaw: -40 },
    { ...LENS, target: { x: -60, y: -60 }, distance: 1850, pitch: 85, yaw: -33 },
  ],
  half: [
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 60, y: -80 }, distance: 1230, pitch: 85, yaw: -14 },
    { ...LENS, screen: { x: 540, y: 1010 }, target: { x: 60, y: -80 }, distance: 1150, pitch: 85, yaw: -9 },
  ],
  opposite: [
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: 20, y: -40 }, distance: 1520, pitch: 84, yaw: 50 },
    { ...LENS, screen: { x: 540, y: 1000 }, target: { x: 10, y: -40 }, distance: 1420, pitch: 84, yaw: 57 },
  ],
  detail: [
    { ...LENS, screen: { x: 540, y: 900 }, target: { x: RACKS.x - 8, y: FACE }, distance: 860, pitch: 82, yaw: -20 },
    { ...LENS, screen: { x: 540, y: 900 }, target: { x: RACKS.x - 8, y: FACE }, distance: 790, pitch: 82, yaw: -12 },
  ],
};

const at: Room['at'] = (_move, camera, { frame, cues, label, ground, accent }) => {
  const look: RoomLook = { wall: ground, floor: '#5E5E5E', ceiling: '#393939', trim: '#7A7A7A', shadow: '#121212' };
  const down = -ROOM.floor;
  const done = doneAt(cues, frame);
  const [black, steel, white, dark] = [paintOf('#1E1E1E'), paintOf('#8E8E8E'), paintOf('#F2F2F2'), paintOf('#2F2F2F')];
  // Channels in the wall, with their elbows at 45°.
  const channel = (points: readonly (readonly [number, number])[]): Mark[] => [...band(points, 54, mix(ground, '#000000', 0.26)), ...band(points, 38, mix(ground, '#000000', 0.14))];
  const units: Unit[] = ['patch', 'patch', 'server', 'blank', { ports: done, name: nameOf(label, done) }, 'second', 'server', 'server', 'patch', 'server', 'blank'];
  const other: Unit[] = ['patch', 'server', 'server', 'blank', 'patch', 'patch', 'server', 'blank', 'server', 'server', 'blank'];
  const rackAt = (i: number) => ({ x: RACKS.x + i * RACKS.step, y: RACKS.y, z: ROOM.floor });
  const frameOf = { frame: black, unit: '#2B2B2B', cable: accent };
  // The plan of the office: a wall point for each port that is on.
  const plan: Mark[] = [rect(30, 30, 840, 540, '#DDDDDD'), ...times(2, () => line([[80, 90], [820, 90], [820, 510], [80, 510], [80, 90]], '#4A4A4A', 10)), line([[360, 90], [360, 330]], '#4A4A4A', 10), line([[360, 420], [360, 510]], '#4A4A4A', 10), line([[360, 260], [560, 260]], '#4A4A4A', 10), line([[650, 260], [820, 260]], '#4A4A4A', 10), ...([[220, 200], [600, 170], [220, 420], [620, 410]] as const).flatMap(([x, y], i) => [rect(x - 34, y - 34, 68, 68, i < done ? '#0A0A0A' : '#B4B4B4'), rect(x - 16, y - 16, 32, 32, '#FFFFFF')])];
  const point = (id: string, wall: 'left' | 'back', x: number, y: number, lit: boolean) => panel(id, wallPlane(ROOM, wall), { x, y, w: 96, h: 96 }, 14, white, [rect(16, 20, 26, 30, '#0A0A0A'), rect(54, 20, 26, 30, '#0A0A0A'), rect(16, 66, 64, 12, lit ? '#0A0A0A' : '#C4C4C4')]);
  const pieces: Furnished[] = [
    ...on(door(wallPlane(ROOM, 'back'), DOOR, down, 100, { frame: dark, leaf: paintOf('#6E6E6E'), handle: '#F2F2F2' }), 'back'),
    ...on(rack('rack 1', rackAt(0), frameOf, units, frame)),
    ...on(rack('rack 2', rackAt(1), frameOf, other, frame)),
    ...on(rack('rack 3', rackAt(2), frameOf, [...other].reverse(), frame)),
    ...on([riser('cabo', { x: RACKS.x + RACK.w / 2 - 22, y: FACE - 4, z: ROOM.floor + RACK.h }, ROOM.ceiling - ROOM.floor - RACK.h - 60, accent)]),
    ...on([join('calha', box(wallPlane(ROOM, 'back'), { x: 900, y: -870, w: 1560, h: 40 }, 430, dark))], 'back'),
    ...on([panel('planta', wallPlane(ROOM, 'right'), { x: 700, y: -430, w: 900, h: 600 }, 20, black, plan)], 'right'),
    ...on([point('ponto 1', 'left', 700, 330, done > 0), point('ponto 2', 'left', 1150, 330, done > 1), point('ponto 3', 'left', 1600, 330, done > 2)], 'left'),
    ...on(reel('bobina', { x: -960, y: 420, z: ROOM.floor }, { side: steel, cable: paintOf('#F2F2F2') })),
    ...on(reel('bobina 2', { x: -940, y: 660, z: ROOM.floor }, { side: steel, cable: paintOf('#2A2A2A') })),
  ];
  const wall = {
    back: [...channel([[770, -900], [770, -560], [1000, -330], [1000, down]]), ...doorway(DOOR, down, '#3A3A3A')],
    left: [...channel([[0, -420], [520, -420], [900, -40], [2060, -40]]), ...[748, 1198, 1648].flatMap((x) => channel([[x, -40], [x, 330]]))],
    right: channel([[0, -620], [2060, -620]]),
    front: channel([[0, -420], [900, -420], [1400, 80], [2500, 80]]),
  };
  const lamps = times(3, (i) => rect(420 + i * 640, 300, 70, 1500, '#F2F2F2'));
  return { places: roomPlaces(ROOM, look, { walls: wall, floor: tiles(ROOM, mix(look.floor, '#000000', 0.22)), ceiling: lamps }, camera), bodies: inShot(ROOM, pieces, camera) };
};

export const serverRoom: Room = {
  visit: {
    size: ROOM,
    height: 900,
    enters: ENTERS,
    stands: STANDS,
    via: { x: ENTERS.x + 20, y: 40 },
    subject: [RACKS.x - 60, FACE, SWITCH_Z],
    hand: [RACKS.x - RACK.w / 2 + 30, FACE + 14, SWITCH_Z],
    shots: SHOTS,
  },
  light: LIGHT,
  shadow: '#262626',
  label: { w: RACK.tag.w - 16, size: 42 },
  at,
};

/** Version 2: the camera goes to the right, so the label is off the edge of the screen. */
const SHOTS_V2: Shots = {
  ...SHOTS,
  half: [
    { ...SHOTS.half[0], target: { x: 92, y: -80 } },
    { ...SHOTS.half[1], target: { x: 92, y: -80 } },
  ],
  opposite: [
    { ...SHOTS.opposite[0], target: { x: 82, y: -114 } },
    { ...SHOTS.opposite[1], target: { x: 62, y: -120 } },
  ],
};

/** Version 2, too: from the door the rack is at the edge and its label is not there to be read. */
export const serverRoomV2: Room = {
  ...serverRoom,
  visit: { ...serverRoom.visit, shots: SHOTS_V2 },
  at: (move, camera, now) => {
    const { places, bodies } = at(move, camera, now);
    return { places, bodies: now.shot === 'door' ? bodies.map((body) => plain(body)) : bodies };
  },
};

/** Version 3: `detail` is seen from a little farther and lower on the frame, so the top of the racks is below the title. */
const SHOTS_V3: Shots = {
  ...SHOTS_V2,
  detail: [
    { ...SHOTS.detail[0], screen: { x: 540, y: 1130 }, distance: 1140 },
    { ...SHOTS.detail[1], screen: { x: 540, y: 1130 }, distance: 1070 },
  ],
};
export const serverRoomV3: Room = { ...serverRoomV2, visit: { ...serverRoomV2.visit, shots: SHOTS_V3 } };
