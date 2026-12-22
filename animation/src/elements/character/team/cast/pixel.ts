import { drawn, flap, laid, lit } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { line } from '../../client/cast/canvas.ts';
import { CLOTH, LONG, loose, pocket, WAYS, wide } from './kit.ts';

const { black, graphite, metal, gray, red, white } = CLOTH;
const hip: ArmPose = { elbow: [86, -196, -4], hand: [52, -150, 20], shape: 'loose', angle: 140 };
const thumb: ArmPose = { elbow: [-88, -190, 20], hand: [-70, -236, 92], shape: 'thumb', angle: -14 };
const ahead: ArmPose = { elbow: [-92, -196, 26], hand: [-72, -218, 104], shape: 'open', angle: -52 };

export const pixel: MemberLook = {
  taller: 18,
  tall: 467,
  tones: { base: '#DDA681', shade: '#BE835D', deep: '#96603F', lip: '#A85A4C', iris: '#2A1A14' },
  head: {
    skull: LONG,
    cap: [[-86, 6, 6, 8], [-80, 24, 24, 26], [-66, 37, 36, 46], [-46, 42, 39, 55], [-22, 42, 38, 56], [0, 40, 34, 52], [12, 38, 28, 47], [20, 32, 18, 40]],
    color: '#1F1613',
    opening: 'M-35 -8C-34 -20 -35 -31 -31 -40C-22 -47 -14 -43 -6 -46C6 -49 14 -43 24 -46C32 -46 37 -34 38 -14L48 4L52 14L120 16V80H-120V16L-50 14L-46 4Z',
    tufts: { size: 8.6, glint: '#5F4130' },
    brow: { color: '#1F1613', width: 5.4, high: 19 },
    mouth: { y: 34, smile: 16 },
    dot: { x: 29, y: 21 },
    nose: { y: 17, out: 17 },
    onJaw: ({ skull }) => [laid(skull, 'M-17 48Q2 41 21 48Q15 64 2 64Q-11 64 -17 48Z', '#7C523C', 0.8, 0.5), laid(skull, 'M-12 27Q1 20 15 27Q1 25 -12 27Z', '#7C523C', 0.8, 0.5)],
    lenses: { shape: [[-0.62, -0.82], [0.62, -0.82], [0.9, -0.7], [1, -0.2], [0.94, 0.32], [0.62, 0.84], [0.3, 1], [-0.3, 1], [-0.62, 0.84], [-0.94, 0.32], [-1, -0.2], [-0.9, -0.7]], x: 20, y: 1, w: 18.5, h: 14.6, color: '#5A463E', glass: '#8A4A40', opacity: 0.68, line: 2.8, bridge: -7 },
  },
  trunk: [[-276, 16, 10, 14], [-268, 34, 20, 22], [-254, 56, 27, 28], [-236, 61, 31, 30], [-200, 53, 30, 28], [-165, 50, 29, 27], [-144, 51, 29, 27]],
  shoulders: [54, -246],
  nape: -334,
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(black), laid(trunk, 'M-24 -278Q0 -226 24 -278Z', '#DDA681', 0.5), laid(trunk, lit(light, 'M-24 -278Q-16 -250 -2 -241Q-10 -262 -8 -278Z'), '#BE835D', 0.6), drawn(trunk, 'M-26 -274Q0 -222 26 -274', graphite, 5, 1), laid(trunk, lit(light, 'M14 -270C28 -236 28 -196 16 -144H30V-270Z'), '#000000', 1, 0.34),
    laid(trunk, 'M-24 -272C-35 -236 -33 -196 -22 -144L-17 -144C-28 -196 -30 -236 -19 -272Z', metal, 3), laid(trunk, 'M24 -272C35 -236 33 -196 22 -144L17 -144C28 -196 30 -236 19 -272Z', metal, 3),
    laid(trunk, 'M-24 -278C-35 -236 -33 -196 -22 -139H-190V-278Z', white, 6), laid(trunk, 'M24 -278C35 -236 33 -196 22 -139H190V-278Z', white, 6), shades(6, 0.2, 0),
    ...[-48, 32].flatMap((x) => [flap(trunk, light, `M${x} -214H${x + 19}V-190H${x}Z`, '#EDEDEF', 8, gray), laid(trunk, `M${x} -214H${x + 19}V-209H${x}Z`, gray, 8.4)]),
    laid(trunk, 'M38 -224H43V-208H38Z', red, 10), flap(wide, light, 'M-30 -280L-14 -270L-32 -230L-52 -262ZM30 -280L14 -270L32 -230L52 -262Z', white, 11, gray),
  ],
  back: ({ trunk, light }) => [
    drawn(trunk, 'M-54 -226Q0 -216 54 -226', '#B9B9BE', 2.4, 7), drawn(trunk, 'M-5 -219V-146M5 -219V-146', '#C9C9CE', 2.2, 7), drawn(trunk, 'M-60 -148Q0 -142 60 -148', '#C9C9CE', 2, 7),
    flap(trunk, light, 'M-44 -276Q0 -272 44 -276L40 -256Q0 -246 -40 -256Z', '#F4F4F5', 7, gray), laid(trunk, 'M-7 -219H7V-210H-7Z', red, 8),
  ],
  // Weight on one leg, the other bent with its heel up.
  legs: { width: [20, 15, 12], left: { hip: [-20, -160, 0], knee: [-20, -84, 4], foot: [-14, -15, -6], toe: -26 }, right: { hip: [20, -160, 0], knee: [40, -92, 34], foot: [22, -13, 10], toe: 34, heel: 12 }, shoe: 'sneaker', colors: ['#F2F2F2', '#B4B4B8'], color: '#26262B', hem: { color: '#4A4A52', out: true } },
  sleeve: { color: white, dark: '#DDDDDD', covers: -0.42, cuff: gray, width: [16, 12, 8.6] },
  onArm: [(c) => line(c, 'M0 -6V12M0 4Q7 2 8 9M0 8Q-6 6 -7 13', '#6E4C40', 2.8)],
  poses: {
    neutral: { shift: 2, tilt: -5, near: thumb, far: hip },
    smile: { shift: 2, tilt: 5, near: { elbow: [-94, -200, 24], hand: [-80, -254, 88], shape: 'thumb', angle: -10 }, far: hip },
    doubt: { shift: 3, tilt: 8, near: { elbow: [-86, -194, 44], hand: [-34, -252, 100], shape: 'closed', angle: -66 }, far: { elbow: [84, -190, 14], hand: [6, -180, 74], shape: 'closed', angle: -172 } },
    discovery: { shift: 1, tilt: -3, nod: -0.05, near: { elbow: [-96, -214, 24], hand: [-92, -284, 72], shape: 'point', angle: -72 }, far: hip },
    focused: { shift: 4, tilt: 3, nod: 0.05, near: { elbow: [-88, -188, 22], hand: [-38, -188, 98], shape: 'flat', angle: -6 }, far: { elbow: [84, -188, 22], hand: [36, -186, 92], shape: 'flat', angle: -174 } },
    listening: { shift: 6, tilt: 6, nod: 0.02, turn: 6, near: { elbow: [-84, -190, 0], hand: [-54, -148, 28], shape: 'loose', angle: 42 }, far: hip },
    talking: { shift: 2, tilt: -1, near: ahead, far: hip },
  },
  speech: [{ near: wide(54), far: hip }, { near: loose(54), far: hip }, { near: ahead, far: hip }, { near: pocket(54), far: hip }],
  carries: { far: { elbow: [86, -190, 18], hand: [22, -180, 80], shape: 'flat', angle: 0, tool: 'drive' } },
  motion: { seconds: 0.4, way: WAYS.square, sway: 0.6, phase: 0.9 },
};
