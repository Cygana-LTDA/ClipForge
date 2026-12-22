import { drawn, flap, inks, laid, lit } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { ellipse } from '../space.ts';
import { CLOTH, JAW, JAW_PLANE, loose, pocket, WAYS, wide, WIDE } from './kit.ts';

const { black, graphite, metal, gray, light: clear } = CLOTH;
const rest: ArmPose = { elbow: [96, -190, -2], hand: [58, -150, 20], shape: 'hidden' };
const low: ArmPose = { elbow: [-96, -188, 6], hand: [-66, -142, 36], shape: 'loose', angle: 62 };
const ahead: ArmPose = { elbow: [-100, -194, 24], hand: [-80, -212, 104], shape: 'open', angle: -46 };

export const atomx: MemberLook = {
  taller: 0,
  tall: 428,
  tones: { base: '#DCA57F', shade: '#BB815B', deep: '#925D3D', lip: '#A9564C', iris: '#2E1B12' },
  head: {
    skull: WIDE,
    cap: [[-88, 6, 8, 6], [-82, 25, 26, 24], [-68, 41, 39, 46], [-46, 45, 40, 57], [-22, 44, 38, 58], [2, 42, 34, 54], [14, 40, 30, 48], [24, 34, 20, 40]],
    color: '#211814',
    opening: 'M-38 -2C-37 -14 -37 -26 -32 -34C-26 -42 -12 -50 0 -44C10 -48 22 -36 32 -45C38 -38 41 -28 40 -8L50 5L54 17L120 20V74H-120V20L-52 17L-47 5Z',
    brow: { color: '#1D1512', width: 9, high: 15 },
    eyes: { y: 1 },
    mouth: { y: 32, smile: 15 },
    jaw: { shape: 'M-38 0C-36 18 -33 28 -26 31C-23 24 -17 19 -9 18.5C-4 18 -1 19 2 20.5C6 19 10 18 15 18.5C23 19 28 24 31 31C37 28 40 18 42 0C44 24 41 38 34 47C26 57 14 62 3 62C-8 62 -22 57 -30 47C-37 38 -40 24 -38 0Z', rings: JAW, color: '#211814', clear: '#33241D', plane: JAW_PLANE },
    onJaw: ({ jaw }) => [inks([]), laid(jaw, 'M-19 31Q-15 25 2 26Q20 25 23 31Q23 41 11 43H-6Q-18 41 -19 31Z', '#DCA57F', 2.4), laid(jaw, 'M-4 43Q2 39 9 43L7 50H-2Z', '#211814', 2.6)],
    onBack: (cap) => [drawn(cap, 'M-32 -60C-40 -34 -36 -10 -26 14M-16 -72C-22 -44 -18 -14 -9 18M4 -74C6 -44 6 -14 6 20M22 -68C30 -42 26 -12 20 16', '#5C4031', 2.4, 1)],
    onCap: ({ cap }) => [laid(cap, 'M-36 -34C-34 -58 -12 -74 14 -72C32 -70 42 -58 40 -44C28 -36 14 -48 0 -43C-14 -49 -28 -42 -36 -34Z', '#211814', 3), drawn(cap, 'M-32 -52C-20 -68 -4 -62 6 -73M-14 -51C4 -56 14 -70 30 -67M12 -50C25 -50 35 -54 40 -64M-60 -46C-50 -58 -44 -60 -38 -58M-84 -40C-74 -52 -66 -54 -58 -52M58 -44C66 -52 72 -54 80 -50', '#5C4031', 3, 1)],
  },
  trunk: [[-276, 20, 12, 16], [-268, 46, 24, 26], [-254, 72, 32, 33], [-234, 78, 38, 36], [-200, 66, 36, 33], [-165, 58, 34, 31], [-142, 57, 34, 31]],
  shoulders: [68, -244],
  nape: -322,
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(black), shades(0, 0.3, 0.1), laid(trunk, lit(light, 'M20 -270L16 -206L14 -142H28V-270Z'), '#000000', 1, 0.35), drawn(trunk, 'M0 -252V-210', '#5C5C64', 2.4, 1), ...[-242, -224].map((y) => laid(trunk, ellipse(0, y, 2.8, 2.8, 12), gray, 1.4)),
    laid(trunk, 'M-42 -272L-17 -206L-14 -142H-9L-12 -206L-36 -272Z', '#77777D', 3), laid(trunk, 'M42 -272L17 -206L14 -142H9L12 -206L36 -272Z', '#77777D', 3),
    laid(trunk, 'M-42 -276L-17 -206L-14 -142H-190V-230L-86 -276Z', clear, 6), laid(trunk, 'M42 -276L17 -206L14 -142H190V-230L86 -276Z', clear, 6), shades(6, 0.24, 0.5),
    ...[-52, 24].flatMap((x) => [flap(trunk, light, `M${x} -204H${x + 28}V-180L${x + 20} -172H${x}Z`, '#CFCFD4', 9, '#77777D'), laid(trunk, `M${x} -205H${x + 28}V-197H${x}Z`, '#9C9CA4', 10)]),
    laid(trunk, 'M-190 -152H190V-141H-190Z', '#101012', 7), laid(trunk, 'M-10 -155H11V-139H-10Z', metal, 9),
    flap(wide, light, 'M-32 -282L-1 -252L-21 -232L-46 -264ZM32 -282L1 -252L21 -232L46 -264Z', graphite, 11, '#141417'), drawn(wide, 'M-21 -232L-46 -264M21 -232L46 -264', '#6A6A74', 2.4, 11.6),
  ],
  back: ({ trunk, light }) => [
    drawn(trunk, 'M-74 -226Q0 -212 74 -226', '#8E8E96', 2.6, 8), drawn(trunk, 'M-30 -217L-24 -154M30 -217L24 -154', '#9C9CA4', 2.4, 8), laid(trunk, 'M-26 -205H26V-196H-26Z', '#F4F4F6', 8), drawn(trunk, 'M-26 -205H26M-26 -196H26', '#8E8E96', 1.6, 8.4),
    ...[-34, 26].map((x) => laid(trunk, `M${x} -156H${x + 8}V-138H${x}Z`, '#2A2A2F', 9)),
    flap(trunk, light, 'M-52 -275Q0 -270 52 -275L46 -254Q0 -243 -46 -254Z', graphite, 8, '#141417'),
  ],
  // Firm and wide, feet out.
  legs: { width: [25, 20, 17], left: { hip: [-27, -150, 0], knee: [-42, -80, 14], foot: [-52, -16, 6], toe: -58 }, right: { hip: [27, -150, 0], knee: [42, -80, 14], foot: [52, -16, 6], toe: 58 }, shoe: 'boot', colors: ['#6A5238', '#2A2018'], color: '#33333A', pockets: true },
  sleeve: { color: black, covers: -0.2, cuff: graphite, width: [19, 15.5, 10.5] },
  poses: {
    neutral: { shift: 2, tilt: 2, near: low, far: rest },
    smile: { shift: 2, tilt: -3, near: { elbow: [-100, -196, 22], hand: [-88, -240, 90], shape: 'thumb', angle: -14 }, far: rest },
    doubt: { shift: 4, tilt: 8, near: { elbow: [-96, -194, 40], hand: [-44, -240, 100], shape: 'closed', angle: -68 }, far: { elbow: [92, -188, 16], hand: [6, -178, 78], shape: 'closed', angle: -172 } },
    discovery: { shift: 2, tilt: -2, nod: -0.05, near: { elbow: [-106, -208, 22], hand: [-104, -274, 72], shape: 'point', angle: -72 }, far: rest },
    focused: { shift: 4, tilt: 5, nod: 0.05, near: { elbow: [-96, -190, 26], hand: [-40, -192, 102], shape: 'closed', angle: -20 }, far: { elbow: [92, -188, 24], hand: [40, -186, 96], shape: 'point', angle: -174 } },
    listening: { shift: 6, tilt: 6, nod: 0.03, turn: 6, near: low, far: rest },
    talking: { shift: 2, tilt: 1, near: ahead, far: rest },
  },
  speech: [{ near: wide(68), far: rest }, { near: loose(68), far: rest }, { near: ahead, far: rest }, { near: pocket(68), far: rest }],
  carries: { near: { elbow: [-94, -190, 24], hand: [-34, -206, 104], shape: 'closed', angle: -12, tool: 'plug' } },
  motion: { seconds: 0.8, way: WAYS.steady, sway: 0.5, phase: 1.4 },
};
