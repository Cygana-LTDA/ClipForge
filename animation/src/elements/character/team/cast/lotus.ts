import { box, fill, line, oval } from '../../client/cast/canvas.ts';
import { drawn, flap, laid, lit } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { ellipse } from '../space.ts';
import { CLOTH, JAW, JAW_PLANE, LONG, loose, pocket, WAYS, wide } from './kit.ts';

const { black, graphite, metal, light: clear, red } = CLOTH;
const GOLD = '#D8B25A';
const rest: ArmPose = { elbow: [84, -200, 0], hand: [50, -148, 26], shape: 'hidden' };
const ahead: ArmPose = { elbow: [-94, -208, 30], hand: [-70, -214, 110], shape: 'open', angle: -36 };
const open: ArmPose = { elbow: [88, -204, 24], hand: [62, -200, 100], shape: 'flat', angle: -150 };

export const lotus: MemberLook = {
  taller: 40,
  tall: 511,
  tones: { base: '#F2CBB0', shade: '#DAA78B', deep: '#B97F63', lip: '#B8655C', iris: '#4A6A72' },
  head: {
    skull: LONG.map(([y, ...rest]) => [y * 0.96, ...rest] as const),
    cap: [[-90, 6, 14, -2], [-84, 26, 32, 12], [-70, 40, 42, 40], [-48, 43, 41, 55], [-22, 42, 37, 57], [2, 40, 33, 53], [14, 38, 28, 47], [24, 32, 18, 40]],
    color: '#9C6B3B',
    opening: 'M-33 4C-30 -10 -30 -27 -23 -37C-12 -48 4 -54 20 -50C32 -48 38 -38 39 -20L47 3L52 15L120 18V74H-120V18L-50 16L-43 8Z',
    edge: 'M-34 2C-31 -12 -31 -28 -23 -38C-12 -49 4 -55 20 -51C32 -49 39 -39 40 -20L36 -18C34 -32 28 -41 18 -43C4 -46 -10 -40 -18 -31C-26 -22 -27 -10 -30 2Z',
    brow: { color: '#8E6238', width: 5.4, high: 19 },
    mouth: { y: 32, smile: 18 },
    jaw: { shape: 'M-34 6C-32 22 -28 30 -22 31C-19 24 -12 20 -6 20C-1 20 2 21 4 22C8 20 12 19 17 21C23 23 28 28 30 33C36 30 39 20 41 6C43 26 40 40 34 49C26 60 15 66 5 66C-7 66 -21 59 -28 48C-34 38 -36 24 -34 6Z', rings: JAW, color: '#B07A48', clear: '#C79258', plane: JAW_PLANE },
    onJaw: ({ jaw }) => [drawn(jaw, 'M-20 44L-14 58M-6 52L-3 62M10 54L10 62M24 48L20 58', '#8E5E34', 2, 2.6), laid(jaw, ellipse(3, 32.5, 19, 8.4), '#F2CBB0', 2.4)],
    onCap: ({ cap, light, within }) => [
      within(laid(cap, 'M-26 -36C-30 -60 -8 -80 18 -80C38 -78 46 -62 42 -36C36 -44 28 -49 18 -50C2 -53 -14 -47 -26 -36Z', '#000000', 2, 0.22, -2 * light, 4)),
      laid(cap, 'M-26 -36C-32 -60 -10 -80 18 -80C38 -78 47 -62 42 -34C38 -45 29 -50 18 -51C2 -54 -14 -48 -26 -36Z', '#BC8850', 6),
      drawn(cap, 'M-22 -40C-18 -58 0 -68 26 -68M-24 -46C-20 -68 0 -76 22 -76M-10 -48C2 -56 20 -58 36 -52', '#6F4926', 2.4, 6.6),
      drawn(cap, 'M-40 -10C-48 -30 -40 -56 -22 -66M-60 -4C-68 -30 -58 -56 -40 -66M-84 4C-90 -24 -80 -50 -60 -62M-108 8C-112 -20 -100 -44 -84 -56M50 -6C58 -26 52 -48 46 -56M72 2C78 -24 70 -46 60 -56', '#6F4926', 2.2, -2),
    ],
    lenses: { shape: [[-0.6, -0.95], [0.6, -0.95], [0.92, -0.72], [1, -0.2], [1, 0.3], [0.86, 0.76], [0.5, 1], [-0.5, 1], [-0.86, 0.76], [-1, 0.3], [-1, -0.2], [-0.92, -0.72]], x: 19.5, y: 1.5, w: 16.5, h: 12.6, color: '#5B4A3C', glass: '#FFFFFF', opacity: 0.18, line: 2.8, bridge: -4 },
  },
  trunk: [[-294, 18, 12, 14], [-286, 38, 22, 23], [-270, 60, 29, 29], [-250, 63, 33, 31], [-205, 57, 32, 30], [-160, 62, 34, 32], [-120, 68, 37, 35]],
  shoulders: [54, -262],
  nape: -346,
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(black), drawn(trunk, 'M-12 -286Q-6 -240 0 -234Q6 -240 12 -286', GOLD, 2.6, 1), laid(trunk, ellipse(0, -228, 4.8, 6.8, 18), GOLD, 2), laid(trunk, lit(light, 'M10 -290L6 -230L2 -164L28 -290Z'), '#000000', 1.4, 0.3),
    laid(trunk, 'M-26 -296L0 -164L-9 -115H-190V-296Z', clear, 6), laid(trunk, 'M26 -296L0 -164L9 -115H190V-296Z', clear, 6), laid(trunk, 'M0 -164L-9 -112H9Z', metal, 2), shades(6, 0.24, 0.55),
    laid(trunk, ellipse(4, -152, 3.8, 3.8, 14), '#55555C', 8), laid(trunk, ellipse(5, -136, 3.8, 3.8, 14), '#55555C', 8), drawn(trunk, 'M-52 -172L-32 -168M32 -168L52 -172', '#9A9AA0', 3, 7), laid(trunk, 'M36 -222L54 -227L55 -220L37 -215Z', red, 8),
    flap(wide, light, 'M-24 -296L-50 -262L-33 -248L-40 -238L0 -160L-14 -250Z', '#F4F4F5', 11, '#9A9AA0'), flap(wide, light, 'M24 -296L50 -262L33 -248L40 -238L0 -160L14 -250Z', '#FAFAFB', 11, '#9A9AA0'), flap(wide, light, 'M-24 -300L-1 -272L-17 -254L-34 -284ZM24 -300L1 -272L17 -254L34 -284Z', graphite, 14, '#141417'),
  ],
  // Crossed at the ankles, loose.
  legs: { width: [19, 14, 11.5], left: { hip: [-17, -166, 0], knee: [-4, -86, 16], foot: [26, -5, 30], toe: 24 }, right: { hip: [19, -166, 0], knee: [16, -88, -4], foot: [2, -5, -16], toe: 58 }, shoe: 'dress', colors: ['#5A3E29', '#1A120C'], color: '#2B2B30' },
  sleeve: { color: clear, dark: '#C4C4C9', covers: 0.86, cuff: black, width: [17, 13.5, 9] },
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
