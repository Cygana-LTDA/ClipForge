import { area, drawn, laid, lit, stroke } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { hull, lens } from '../space.ts';
import { LONG, loose, pocket, WAYS, wide } from './kit.ts';

const SHIRT = '#23242D';
const HAIR = '#17141A';
const SKIN = '#EBC1A3';
const RED = '#D3212F';
const TATTOO = '#3B434C';
const DARK = '#24272D';
const FADED = '#565A5E';
const rest: ArmPose = { elbow: [88, -190, 2], hand: [70, -138, 26], shape: 'loose', angle: 84 };
const hip: ArmPose = { elbow: [92, -194, -4], hand: [54, -150, 20], shape: 'hidden' };
const ahead: ArmPose = { elbow: [-96, -196, 26], hand: [-74, -216, 104], shape: 'open', angle: -48 };

export const lotusCrew: MemberLook = {
  taller: 22,
  tall: 462,
  tones: { base: SKIN, shade: '#CC9A7A', deep: '#A06D4E', lip: '#AE6259', iris: '#3A2317' },
  head: {
    skull: LONG,
    cap: [[-74, 8, 8, 10], [-70, 26, 25, 28], [-60, 38, 37, 46], [-44, 43, 40, 55], [-22, 43, 38, 58], [0, 41, 34, 56], [12, 39, 28, 52], [24, 35, 18, 46]],
    color: HAIR,
    opening: 'M-35 -4C-36 -16 -37 -25 -33 -31C-29 -25 -25 -33 -20 -32C-15 -27 -11 -37 -5 -36C1 -29 6 -39 12 -38C17 -31 23 -40 29 -37C35 -33 38 -24 39 -12L48 4L52 14L120 16V80H-120V16L-50 14L-46 4Z',
    edge: 'M-35 -4C-36 -16 -37 -25 -33 -31C-29 -25 -25 -33 -20 -32C-15 -27 -11 -37 -5 -36C1 -29 6 -39 12 -38C17 -31 23 -40 29 -37C35 -33 38 -24 39 -12L36 -12C35 -22 32 -28 28 -31C23 -34 18 -25 12 -31C6 -33 1 -23 -5 -30C-11 -31 -15 -21 -20 -26C-25 -27 -29 -19 -32 -24C-34 -18 -33 -12 -33 -4Z',
    tufts: { size: 6.6, glint: '#4A4350' },
    brow: { color: HAIR, width: 6, high: 17 },
    eyes: { y: 1, open: 0.84 },
    mouth: { y: 35, smile: 16 },
    nose: { y: 18, out: 17 },
    hoops: true,
    onJaw: ({ skull }) => [
      laid(skull, 'M-40 12C-36 34 -26 54 2 66C30 54 38 34 42 12C36 30 28 42 20 44Q2 38 -17 44C-26 42 -34 30 -40 12Z', '#4A342B', 0.7, 0.2),
      laid(skull, 'M-12 51Q2 44 16 51Q15 64 7 68H-3Q-11 64 -12 51Z', HAIR, 0.9),
      laid(skull, 'M-14 29Q-6 23 1 25Q9 23 17 29Q8 27 1 28Q-6 27 -14 29Z', HAIR, 0.9, 0.72),
    ],
    onNose: ({ skull, light }) => [
      // Ring under the nose.
      stroke([skull.ahead(-3.6, 25, 7), skull.ahead(-3.2, 29, 9), skull.ahead(0, 30.6, 10), skull.ahead(3.2, 29, 9), skull.ahead(3.6, 25, 7)], light > 0 ? '#D5D8DD' : '#E4E6EA', 1.9),
    ],
    onCap: ({ cap }) => [
      laid(cap, 'M-35 -24C-42 -42 -30 -58 -10 -61C-24 -52 -27 -42 -20 -27C-25 -29 -30 -19 -35 -24ZM-9 -30C-19 -44 -8 -60 12 -62C2 -53 1 -44 11 -31C5 -34 -1 -24 -9 -30ZM13 -31C7 -43 15 -57 32 -56C26 -48 31 -42 39 -25C32 -35 22 -25 13 -31Z', '#26222B', 3),
      drawn(cap, 'M-31 -30C-34 -42 -26 -52 -15 -56M-8 -35C-11 -44 -2 -54 8 -57M17 -35C15 -43 20 -50 28 -52M-60 -26C-62 -38 -54 -48 -46 -52M-60 -4C-66 -12 -64 -20 -58 -26M58 -22C62 -36 56 -46 50 -50', '#4A4350', 2.4, 3.6),
    ],
  },
  trunk: [[-276, 18, 11, 14], [-268, 38, 21, 23], [-254, 60, 28, 29], [-234, 65, 33, 32], [-200, 61, 33, 31], [-165, 60, 33, 31], [-130, 62, 34, 32]],
  shoulders: [58, -246],
  nape: -334,
  clothes: ({ trunk, light, base, shades }) => [
    base(SHIRT), shades(0, 0.36, 0.1),
    laid(trunk, 'M-25 -278Q0 -240 25 -278Z', SKIN, 0.5), laid(trunk, lit(light, 'M-25 -278Q-14 -252 -2 -259Q-9 -268 -8 -278Z'), '#CC9A7A', 0.6), drawn(trunk, 'M-27 -274Q0 -236 27 -274', '#3E404D', 5, 1),
    // Folds of a loose shirt.
    drawn(trunk, 'M-46 -222C-38 -210 -28 -204 -16 -202M-52 -164C-38 -156 -26 -154 -12 -156M48 -190C40 -180 32 -176 22 -174M40 -146C32 -142 24 -141 16 -142', '#14151B', 2.6, 0.8),
    drawn(trunk, 'M-90 -137H90', '#3E404D', 1.8, 0.8),
    laid(trunk, 'M31 -249C41 -238 43 -226 37 -213H25C19 -226 21 -238 31 -249Z', RED, 1.4), laid(trunk, 'M15 -236C24 -232 27 -224 25 -213Q17 -213 14 -219Q11 -227 15 -236ZM47 -236C38 -232 35 -224 37 -213Q45 -213 48 -219Q51 -227 47 -236Z', '#B01825', 1.4),
  ],
  back: ({ trunk }) => [
    drawn(trunk, 'M-27 -272Q0 -260 27 -272', '#3E404D', 5, 1), drawn(trunk, 'M-60 -238Q0 -226 60 -238', '#14151B', 2.6, 0.8),
    drawn(trunk, 'M-48 -196C-36 -186 -24 -182 -12 -184M46 -176C36 -168 26 -166 14 -168M-40 -148C-30 -144 -20 -143 -10 -145', '#14151B', 2.6, 0.8),
  ],
  behind: (bone) => {
    // Hair on the nape, longer than the cap.
    const lock = [[-30, -366, -20], [-33, -340, -24], [-30, -322, -26], [-20, -308, -26], [-8, -314, -26], [8, -314, -26], [20, -308, -26], [30, -322, -26], [33, -340, -24], [30, -366, -20]].map(([x, y, z]) => {
      const [a, b] = lens(bone([x, y, z]));
      return { x: a, y: b };
    });
    return [area(hull(lock), HAIR)];
  },
  // At ease, feet a little apart.
  legs: { width: [25, 21, 17], left: { hip: [-24, -156, 0], knee: [-28, -86, 8], foot: [-28, -14, 2], toe: -30 }, right: { hip: [24, -156, 0], knee: [36, -88, 14], foot: [32, -14, 10], toe: 34 }, shoe: 'sneaker', colors: ['#1C1C20', '#E4E4E6'], color: '#3A3A41', hem: { color: '#2B2B31', out: false }, pockets: true },
  sleeve: { color: SHIRT, dark: '#1B1C23', covers: -0.28, cuff: '#30323D', width: [19, 15, 9] },
  marks: [
    { side: -1, part: 'upper', shapes: [['M1.4 -1.4V1.4H0.95L0.88 0.9L0.93 0.55L0.83 0.2L0.91 -0.1L0.84 -0.5L0.93 -0.8L0.9 -1.4Z', TATTOO]] },
    { side: -1, part: 'lower', shapes: [['M-0.4 -1.4H0.8Q0.86 -0.5 0.83 0Q0.8 0.6 0.84 1.4H-0.4Z', TATTOO], ['M0.02 -0.62H0.8V-0.4H0.02Z', '#56606B']] },
    { side: 1, part: 'lower', shapes: [
      ['M0.12 0.1Q0.2 -0.9 0.34 -0.7Q0.44 -1.1 0.52 -0.6Q0.68 -0.7 0.7 0Q0.68 0.7 0.52 0.6Q0.44 1 0.34 0.65Q0.2 0.8 0.12 0.1Z', FADED],
      ['M0.3 0Q0.3 -0.5 0.4 -0.5Q0.5 -0.5 0.5 -0.22L0.57 -0.2V0.22L0.5 0.24Q0.5 0.5 0.4 0.5Q0.3 0.5 0.3 0Z', '#C9AD98'],
      ['M0.4 -0.32H0.46V-0.08H0.4ZM0.4 0.08H0.46V0.32H0.4Z', DARK],
    ] },
  ],
  poses: {
    neutral: { shift: 2, tilt: -2, near: loose(58), far: rest },
    smile: { shift: 2, tilt: 4, near: { elbow: [-98, -200, 24], hand: [-84, -250, 90], shape: 'thumb', angle: -12 }, far: rest },
    doubt: { shift: 3, tilt: 8, near: { elbow: [-90, -196, 44], hand: [-38, -248, 102], shape: 'closed', angle: -66 }, far: { elbow: [88, -190, 14], hand: [8, -180, 76], shape: 'closed', angle: -172 } },
    discovery: { shift: 1, tilt: -3, nod: -0.05, near: { elbow: [-102, -212, 24], hand: [-100, -280, 74], shape: 'point', angle: -72 }, far: rest },
    focused: { shift: 4, tilt: 4, nod: 0.05, near: { elbow: [-92, -190, 24], hand: [-40, -190, 100], shape: 'flat', angle: -8 }, far: { elbow: [88, -188, 24], hand: [40, -186, 94], shape: 'flat', angle: -172 } },
    listening: { shift: 6, tilt: 6, nod: 0.02, turn: 6, near: loose(58), far: rest },
    talking: { shift: 2, tilt: 1, near: ahead, far: rest },
  },
  speech: [{ near: wide(58), far: rest }, { near: loose(58), far: hip }, { near: ahead, far: rest }, { near: pocket(58), far: rest }],
  carries: { far: { elbow: [88, -190, 18], hand: [26, -180, 80], shape: 'closed', angle: 10, tool: 'folder' } },
  motion: { seconds: 0.55, way: WAYS.settle, sway: 1, phase: 2.3 },
};
