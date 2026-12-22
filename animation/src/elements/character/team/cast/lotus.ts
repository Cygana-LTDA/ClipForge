import { box, fill, line, oval } from '../../client/cast/canvas.ts';
import { area, drawn, flap, laid, lit, type Ink } from '../ink.ts';
import type { ArmPose, HeadParts, MemberLook } from '../look.ts';
import { ellipse, type Volume } from '../space.ts';
import { LONG, loose, pocket, WAYS, wide } from './kit.ts';

const GOLD = '#D8B25A';
const POLO = '#2B2D37';
const POLO_EDGE = '#15161B';
const SKIN = '#F0C9B0';
const TATTOO = '#4E5A63';
const HAIR = { base: '#6E4C34', dark: '#4A3122', clear: '#96704C', tip: '#B08A5E' } as const;
const BEARD = { base: '#C09560', clear: '#DDB982', dark: '#94703F' } as const;

/** Three petals of the lotus on the shirts of the crew, `s` units from its middle to a side. */
export const petals = (x: number, y: number, s: number): readonly [middle: string, sides: string] => {
  const at = (a: number, b: number) => `${(x + a * s).toFixed(2)} ${(y + b * s).toFixed(2)}`;
  return [
    `M${at(0, -1)}C${at(0.42, -0.5)} ${at(0.52, 0.1)} ${at(0.3, 0.72)}Q${at(0, 0.84)} ${at(-0.3, 0.72)}C${at(-0.52, 0.1)} ${at(-0.42, -0.5)} ${at(0, -1)}Z`,
    [-1, 1].map((side) => `M${at(side, -0.42)}C${at(side * 1.04, 0.1)} ${at(side * 0.84, 0.56)} ${at(side * 0.58, 0.72)}Q${at(side * 0.4, 0.78)} ${at(side * 0.24, 0.72)}Q${at(side * 0.5, 0.2)} ${at(side * 0.5, -0.14)}Q${at(side * 0.74, -0.34)} ${at(side, -0.42)}Z`).join(''),
  ];
};

interface Lock {
  /** Where it grows: angle around the head (0 is the front), height, half width. */
  a: number;
  y: number;
  w: number;
  /** Where its tip is, from there: around, down and out of the head. */
  to: readonly [around: number, down: number, out: number];
  color: string;
}
const LOCKS: readonly Lock[] = [
  // Around the sides and the nape, that show from behind.
  { a: 2.5, y: -14, w: 0.2, to: [0.16, 24, 5], color: HAIR.dark }, { a: -2.5, y: -14, w: 0.2, to: [-0.16, 24, 5], color: HAIR.dark }, { a: 3.14, y: -12, w: 0.2, to: [0.1, 26, 4], color: HAIR.dark },
  { a: 1.75, y: -36, w: 0.2, to: [0.3, 20, 13], color: HAIR.base }, { a: -1.75, y: -36, w: 0.2, to: [-0.3, 20, 13], color: HAIR.base }, { a: 2.3, y: -46, w: 0.22, to: [0.3, 22, 12], color: HAIR.base }, { a: -2.3, y: -46, w: 0.22, to: [-0.3, 22, 12], color: HAIR.base },
  { a: 2.9, y: -50, w: 0.24, to: [0.24, 24, 9], color: HAIR.clear }, { a: -2.8, y: -44, w: 0.22, to: [-0.26, 24, 10], color: HAIR.base },
  // Waves of the top, up and to the sides.
  { a: 1.3, y: -62, w: 0.26, to: [0.42, -4, 16], color: HAIR.base }, { a: -1.3, y: -60, w: 0.26, to: [-0.42, 2, 14], color: HAIR.base }, { a: 0.8, y: -72, w: 0.3, to: [0.5, -14, 14], color: HAIR.clear }, { a: -0.9, y: -72, w: 0.3, to: [-0.5, -10, 11], color: HAIR.clear }, { a: 0.1, y: -78, w: 0.36, to: [0.5, -12, 9], color: HAIR.base }, { a: 2.4, y: -72, w: 0.32, to: [0.4, -6, 11], color: HAIR.clear }, { a: -2.4, y: -72, w: 0.32, to: [-0.4, -6, 11], color: HAIR.base },
  // The parting: a lock to each side of the forehead.
  { a: -0.3, y: -56, w: 0.3, to: [-0.5, 31, 6], color: HAIR.base }, { a: -0.66, y: -50, w: 0.26, to: [-0.36, 27, 7], color: HAIR.clear }, { a: -0.98, y: -44, w: 0.24, to: [-0.34, 25, 10], color: HAIR.base },
  { a: 0.16, y: -58, w: 0.3, to: [0.02, 31, 8], color: HAIR.base }, { a: 0.42, y: -57, w: 0.3, to: [0.16, 36, 9], color: HAIR.base }, { a: 0.34, y: -57, w: 0.17, to: [0.3, 30, 9], color: HAIR.clear }, { a: 0.8, y: -52, w: 0.28, to: [0.3, 31, 11], color: HAIR.base }, { a: 0.74, y: -56, w: 0.16, to: [0.36, 25, 12], color: HAIR.clear }, { a: 1.1, y: -44, w: 0.22, to: [0.36, 24, 13], color: HAIR.base }, { a: -0.02, y: -58, w: 0.12, to: [0.2, 24, 8], color: HAIR.tip },
];
/** A pointed lock over the cap: it goes round the head with it and breaks its outline. */
function lock(cap: Volume, { a, y, w, to: [round, down, out], color }: Lock): Ink {
  const on = (angle: number, height: number, off: number) => {
    const ring = cap.ringAt(height);
    return cap.loose((ring.w + off) * Math.sin(angle), height, ring.c + (ring.d + off) * Math.cos(angle));
  };
  const n = 9;
  const edge = (side: 1 | -1) => Array.from({ length: n + 1 }, (_, i) => {
    const t = i / n;
    return on(a + round * t * t + side * w * (1 - t) ** 0.8 * (1 + 0.5 * t), y + down * t, -2 + (out + 2) * t ** 1.4);
  });
  return area([...edge(-1), ...edge(1).reverse()], color);
}
const hair = ({ cap, within }: HeadParts): Ink[] => [
  ...LOCKS.map((one) => ({ one, front: Math.cos(one.a + cap.turn) })).filter(({ front }) => front > -0.3).sort((p, q) => p.front - q.front).map(({ one }) => lock(cap, one)),
  within(drawn(cap, 'M-10 -58C-18 -66 -30 -62 -36 -48M-4 -62C-14 -76 -30 -72 -40 -60M2 -60C12 -72 28 -70 36 -52M8 -56C16 -62 26 -58 30 -44M-58 -52C-66 -44 -66 -32 -60 -20M-82 -56C-92 -44 -90 -28 -82 -14M56 -54C66 -46 66 -32 60 -20M80 -56C90 -44 88 -28 80 -14', HAIR.dark, 2.4, 3.4)),
  within(drawn(cap, 'M-20 -64C-28 -62 -34 -56 -38 -48M14 -64C24 -64 32 -56 36 -46M-70 -58C-76 -50 -78 -40 -74 -30M70 -58C76 -50 78 -40 74 -30', HAIR.tip, 2, 4)),
];

const rest: ArmPose = { elbow: [84, -200, 0], hand: [50, -148, 26], shape: 'hidden' };
const ahead: ArmPose = { elbow: [-94, -208, 30], hand: [-70, -214, 110], shape: 'open', angle: -36 };
const open: ArmPose = { elbow: [88, -204, 24], hand: [62, -200, 100], shape: 'flat', angle: -150 };

export const lotus: MemberLook = {
  taller: 40,
  tall: 511,
  tones: { base: SKIN, shade: '#D8A58B', deep: '#B67C63', lip: '#BC6A62', iris: '#6B8583' },
  head: {
    skull: LONG.map(([y, ...rest]) => [y * 0.96, ...rest] as const),
    cap: [[-88, 8, 14, 2], [-84, 29, 34, 22], [-70, 44, 46, 46], [-50, 48, 45, 59], [-24, 44, 37, 59], [0, 40, 33, 53], [12, 38, 28, 47], [22, 32, 18, 40]],
    color: HAIR.base,
    opening: 'M-36 0C-36 -12 -36 -22 -34 -29C-28 -32 -24 -38 -17 -45C-10 -50 0 -50 6 -45C14 -42 18 -36 26 -33C32 -32 38 -26 39 -14L47 4L52 15L120 18V74H-120V18L-50 16L-45 6Z',
    edge: 'M-36 0C-36 -12 -36 -22 -34 -29C-28 -32 -24 -38 -17 -45C-10 -50 0 -50 6 -45C14 -42 18 -36 26 -33C32 -32 38 -26 39 -14L36 -13C35 -21 31 -26 25 -27C16 -29 12 -36 4 -39C-2 -43 -9 -43 -14 -39C-21 -32 -25 -27 -31 -24C-33 -18 -33 -10 -33 0Z',
    brow: { color: '#7C5A3C', width: 5.2, high: 17 },
    eyes: { y: 1, open: 0.92 },
    mouth: { y: 34, smile: 17 },
    nose: { y: 17, out: 16 },
    onJaw: ({ skull }) => [
      // Stubble along the jaw, the goatee under the mouth and the moustache.
      laid(skull, 'M-39 8C-36 32 -26 52 2 63C30 52 38 32 41 8C35 28 28 42 18 46Q2 41 -15 46C-26 42 -33 28 -39 8Z', '#A37B4E', 0.7, 0.24),
      laid(skull, 'M-19 47C-14 43 -8 45 -5 44Q2 42 9 44C12 45 18 43 22 47C22 58 14 68 7 70H-4C-12 68 -19 58 -19 47Z', BEARD.base, 1.2), laid(skull, 'M4 44Q10 43 15 45C19 55 13 65 6 69Q9 56 4 44Z', BEARD.clear, 1.4), drawn(skull, 'M-12 50L-8 60M-4 49L-2 62M5 49L5 62M13 50L9 60', BEARD.dark, 1.8, 1.6),
      laid(skull, 'M-19 34C-16 26 -7 21.5 -1 24.5Q1 25.5 3 24.5C9 21.5 19 26 22 34C14 29.6 8 29.4 1.5 30C-5 29.4 -11 29.6 -19 34Z', BEARD.base, 1.6), drawn(skull, 'M-12 28.4L-4 26.4M7 26.4L15 28.4', BEARD.clear, 1.8, 2),
    ],
    onCap: hair,
  },
  trunk: [[-294, 18, 12, 14], [-286, 38, 22, 23], [-270, 60, 29, 29], [-250, 63, 33, 31], [-205, 59, 32, 30], [-160, 60, 33, 31], [-124, 63, 34, 32]],
  shoulders: [55, -262],
  nape: -346,
  clothes: ({ trunk, wide, light, base, shades }) => {
    const [middle, sides] = petals(35, -214, 15);
    return [
      base(POLO), shades(0, 0.34, 0.12),
      // Open collar: the skin, the tattoo under the throat and the chain.
      laid(trunk, 'M-22 -297L0 -238L22 -297Z', SKIN, 0.6), laid(trunk, lit(light, 'M-22 -297L-1 -238L-7 -297Z'), '#D8A58B', 0.7),
      laid(trunk, 'M-8 -258Q-13 -264 -11 -272Q-8 -268 -7 -268Q-8 -274 -5 -279Q-3 -274 -2.4 -271Q-2 -277 0 -282Q2 -277 2.4 -271Q3 -274 5 -279Q8 -274 7 -268Q8 -268 11 -272Q13 -264 8 -258L0 -243Z', TATTOO, 0.9), laid(trunk, 'M-5 -257Q0 -266 5 -257L0 -247Z', SKIN, 1), drawn(trunk, 'M0 -261V-249', TATTOO, 1.6, 1.2),
      laid(trunk, 'M-6 -246H6V-204H-6Z', '#353743', 1.2), drawn(trunk, 'M-6 -246V-204H6V-246', POLO_EDGE, 1.8, 1.4), ...[-232, -214].map((y) => laid(trunk, ellipse(0, y, 2.4, 2.4, 12), '#B4B4B8', 2)),
      drawn(trunk, 'M-46 -206C-38 -196 -28 -192 -16 -190M-50 -152C-38 -146 -26 -144 -14 -146M46 -176C38 -168 30 -166 20 -164', POLO_EDGE, 2.4, 0.8), drawn(trunk, 'M-90 -131H90', '#454856', 1.8, 0.8),
      laid(trunk, sides, '#B01825', 1.6), laid(trunk, middle, '#D3212F', 1.8),
      drawn(trunk, 'M-16 -290C-14 -258 -7 -226 0 -201C7 -226 14 -258 16 -290', GOLD, 1.9, 3), laid(trunk, ellipse(0, -197, 4.6, 5.2, 18), GOLD, 3.6), laid(trunk, ellipse(-0.6, -197.6, 2.2, 2.6, 12), '#F0D68E', 4),
      flap(wide, light, 'M-19 -295L-1 -243L-20 -232L-37 -266Z', POLO, 8, POLO_EDGE), flap(wide, light, 'M19 -295L1 -243L20 -232L37 -266Z', '#343642', 8, POLO_EDGE),
      drawn(wide, 'M-4 -243.5L-20 -236L-34 -265M4 -243.5L20 -236L34 -265', '#D3212F', 2.2, 8.8),
    ];
  },
  back: ({ trunk, light }) => [
    drawn(trunk, 'M-60 -250Q0 -238 60 -250', '#454856', 2, 1), drawn(trunk, 'M-46 -204C-36 -194 -24 -190 -12 -192M46 -184C36 -176 26 -174 14 -176M-42 -148C-30 -144 -20 -143 -8 -145', POLO_EDGE, 2.4, 1), drawn(trunk, 'M-90 -131H90', '#454856', 1.8, 1),
    flap(trunk, light, 'M-46 -294Q0 -291 46 -294L43 -274Q0 -264 -43 -274Z', '#343642', 6, POLO_EDGE), drawn(trunk, 'M-41 -277Q0 -267 41 -277', '#D3212F', 2.4, 6.8),
  ],
  // Crossed at the ankles, loose.
  legs: { width: [19, 14.5, 12], left: { hip: [-17, -166, 0], knee: [-4, -86, 16], foot: [26, -5, 30], toe: 24 }, right: { hip: [19, -166, 0], knee: [16, -88, -4], foot: [2, -5, -16], toe: 58 }, shoe: 'dress', colors: ['#141417', '#4A4C53'], color: '#1F1F24', hem: { color: '#2A2A30', out: false } },
  sleeve: { color: POLO, dark: '#22242C', covers: -0.32, cuff: '#B01825', width: [18, 13.5, 8.8] },
  marks: [
    // A whole sleeve of drawings on one arm: scales, a curl and leaves.
    { side: 1, part: 'upper', shapes: [['M0.5 -1.4H1.4V1.4H0.5L0.58 0.6L0.5 0L0.6 -0.6Z', '#A9AFA8'], ['M0.62 -1Q0.78 -0.5 0.7 0Q0.86 0.3 0.8 1H0.66Q0.74 0.4 0.62 0Q0.7 -0.5 0.62 -1ZM0.9 -1Q1 -0.4 0.92 0.2Q1 0.6 1 1H0.88Q0.9 0.5 0.84 0.2Q0.92 -0.4 0.9 -1Z', TATTOO]] },
    { side: 1, part: 'lower', shapes: [
      ['M-0.4 -1.4H0.8Q0.86 -0.4 0.8 0.2Q0.78 0.8 0.82 1.4H-0.4Z', '#A9AFA8'],
      ['M0 -1Q0.14 -0.5 0.06 0Q0.16 0.5 0.06 1H-0.06V-1ZM0.2 -0.7Q0.36 -0.9 0.44 -0.4Q0.46 0.1 0.34 0.2Q0.24 0.1 0.3 -0.2Q0.34 -0.4 0.2 -0.7ZM0.2 0.4Q0.34 0.3 0.42 0.7L0.36 1.1H0.24ZM0.52 -1Q0.68 -0.6 0.62 -0.1Q0.74 0.3 0.66 0.9H0.54Q0.6 0.4 0.52 0Q0.6 -0.4 0.52 -1ZM0.72 -0.6L0.78 0L0.72 0.5L0.68 0Z', TATTOO],
    ] },
  ],
  onHand: [(c) => { fill(c, oval(15, -4, 1.6), '#5C6670'); fill(c, oval(16, 1, 1.6), '#5C6670'); }],
  onWrist: [(c) => { fill(c, box(-17, -12, 9, 24, 3), '#C9CCD2'); fill(c, oval(-12.5, 0, 8), '#26262B'); line(c, oval(-12.5, 0, 8), '#E4E6EA', 2.6); }],
  poses: {
    neutral: { shift: 4, tilt: 3, nod: 0.02, lean: 2, near: { elbow: [-90, -204, 24], hand: [-34, -192, 100], shape: 'loose', angle: 4 }, far: { elbow: [86, -202, 22], hand: [38, -190, 92], shape: 'loose', angle: -176 } },
    smile: { shift: 4, tilt: 7, nod: 0.04, lean: 4, near: { elbow: [-92, -206, 30], hand: [-88, -186, 112], shape: 'flat', angle: 18 }, far: rest },
    doubt: { shift: 5, tilt: 9, nod: 0.02, lean: 2, near: { elbow: [-88, -208, 42], hand: [-40, -262, 100], shape: 'closed', angle: -68 }, far: { elbow: [86, -204, 14], hand: [8, -194, 76], shape: 'closed', angle: -172 } },
    discovery: { shift: 2, tilt: -3, nod: -0.05, near: { elbow: [-100, -216, 26], hand: [-120, -262, 84], shape: 'open', angle: -108 }, far: { elbow: [98, -216, 22], hand: [120, -256, 74], shape: 'open', angle: -68 } },
    focused: { shift: 6, tilt: 4, nod: 0.06, lean: 3, near: { elbow: [-90, -204, 24], hand: [-30, -200, 104], shape: 'flat', angle: -14 }, far: { elbow: [86, -202, 22], hand: [40, -196, 96], shape: 'flat', angle: -166 } },
    listening: { shift: 7, tilt: 8, nod: 0.04, turn: 6, lean: 3, near: { elbow: [-90, -204, 24], hand: [-34, -192, 100], shape: 'loose', angle: 4 }, far: { elbow: [86, -202, 22], hand: [38, -190, 92], shape: 'loose', angle: -176 } },
    talking: { shift: 4, tilt: 3, nod: 0.02, lean: 2, near: ahead, far: open },
  },
  speech: [{ near: wide(54), far: rest }, { near: loose(54), far: open }, { near: ahead, far: rest }, { near: pocket(54), far: open }],
  carries: { far: { elbow: [86, -200, 16], hand: [26, -186, 78], shape: 'closed', angle: 10, tool: 'folder' } },
  motion: { seconds: 0.85, way: WAYS.settle, sway: 1.2, phase: 0.4 },
};
