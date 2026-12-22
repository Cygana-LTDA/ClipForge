import { fill, line } from '../../client/cast/canvas.ts';
import { drawn, flap, inks, laid, lit } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { ellipse } from '../space.ts';
import { CLOTH, JAW, JAW_PLANE, loose, pocket, WAYS, wide, WIDE } from './kit.ts';

const { gray, metal, rose, white } = CLOTH;
const rest: ArmPose = { elbow: [-92, -188, -6], hand: [-58, -150, 22], shape: 'hidden' };
const hip: ArmPose = { elbow: [96, -188, 10], hand: [64, -146, 44], shape: 'loose', angle: 118 };
const wave: ArmPose = { elbow: [-104, -188, 34], hand: [-104, -226, 112], shape: 'open', angle: -112 };
const ahead: ArmPose = { elbow: [-98, -192, 28], hand: [-78, -204, 108], shape: 'open', angle: -44 };
const open: ArmPose = { elbow: [98, -192, 28], hand: [92, -208, 104], shape: 'open', angle: -76 };

export const irisac: MemberLook = {
  taller: 4,
  tall: 442,
  tones: { base: '#C08860', shade: '#9C6644', deep: '#74482C', lip: '#9C4F48', iris: '#24140E' },
  head: {
    skull: WIDE,
    cap: [[-90, 6, 4, 10], [-84, 24, 22, 32], [-70, 40, 36, 52], [-50, 47, 42, 60], [-26, 48, 42, 61], [0, 45, 38, 56], [14, 42, 30, 50], [24, 36, 20, 42]],
    color: '#1C130F',
    opening: 'M-37 -6C-37 -20 -36 -32 -31 -41C-14 -48 16 -48 34 -42C38 -36 41 -28 40 -12L50 5L54 17L120 20V70H-120V20L-52 17L-47 5Z',
    tufts: { size: 11.5, glint: '#5A3D2D' },
    brow: { color: '#17100E', width: 7.6, high: 17 },
    mouth: { y: 32, smile: 20 },
    dot: { x: 28, y: 13 },
    jaw: { shape: 'M-38 2C-37 22 -33 34 -24 41C-24 31 -23 24 -17 20C-9 16 -4 16 2 18C8 16 13 16 22 20C28 24 28 31 28 41C37 34 41 22 42 2C44 24 41 38 34 48C26 60 13 65 3 65C-8 65 -22 60 -30 48C-37 38 -40 24 -38 2Z', rings: JAW, color: '#1C130F', clear: '#2E201A', plane: JAW_PLANE },
    onJaw: ({ jaw }) => [inks([]), laid(jaw, 'M-19 25Q0 18 20 25Q24 39 12 47Q0 50 -12 47Q-24 39 -19 25Z', '#C08860', 2.4), laid(jaw, 'M-8 48Q0 44 9 48L6 57H-5Z', '#1C130F', 2.6)],
  },
  trunk: [[-274, 20, 12, 16], [-266, 42, 22, 26], [-252, 62, 30, 32], [-230, 70, 36, 36], [-200, 68, 36, 35], [-160, 65, 36, 34], [-136, 64, 35, 33]],
  shoulders: [62, -240],
  nape: -322,
  clothes: ({ trunk, wide, light, base, shades }) => [
    base('#2E2E35'), laid(trunk, 'M-30 -278H30L38 -200L33 -135H-33L-38 -200Z', white), laid(trunk, lit(light, 'M8 -266H34V-136H14Z'), '#000000', 0.3, 0.2), drawn(trunk, 'M0 -254V-138', gray, 2.2, 0.5), ...[-234, -210, -186, -162].map((y) => laid(trunk, ellipse(0, y, 2.8, 2.8, 12), metal, 1)),
    laid(trunk, 'M-24 -268L-32 -200L-27 -136L-22 -136L-27 -200L-19 -268Z', '#16161A', 3), laid(trunk, 'M24 -268L32 -200L27 -136L22 -136L27 -200L19 -268Z', '#16161A', 3), laid(trunk, 'M-24 -274L-32 -200L-27 -131H-190V-274Z', '#2E2E35', 6), laid(trunk, 'M24 -274L32 -200L27 -131H190V-274Z', '#2E2E35', 6), shades(6, 0.34, 0.13),
    ...[-60, 35].flatMap((x) => [flap(trunk, light, `M${x} -222H${x + 26}V-192H${x}Z`, '#3E3E47', 9, '#1A1A1E'), laid(trunk, `M${x - 1} -223H${x + 27}V-213H${x - 1}Z`, '#565661', 10)]), laid(trunk, ellipse(48, -238, 6, 6, 18), rose, 9),
    laid(trunk, 'M-19 -278L0 -255L-10 -240L-25 -264Z', '#EDEDEF', 6), laid(trunk, 'M19 -278L0 -255L10 -240L25 -264Z', white, 6), flap(wide, light, 'M-27 -276L-13 -264L-33 -222L-60 -256ZM27 -276L13 -264L33 -222L60 -256Z', '#565661', 12, '#26262B'), drawn(wide, 'M-33 -266L-46 -248M-26 -262L-40 -236M33 -266L46 -248M26 -262L40 -236', '#7D7D89', 2, 12.6),
  ],
  back: ({ trunk, light }) => [
    drawn(trunk, 'M-68 -224Q-30 -214 0 -208Q30 -214 68 -224', '#5C5C68', 2.6, 8), drawn(trunk, 'M-26 -212L-20 -148M26 -212L20 -148', '#50505B', 2.4, 8), laid(trunk, 'M-190 -148H190V-134H-190Z', '#3E3E47', 8), drawn(trunk, 'M-80 -147Q0 -142 80 -147', '#6A6A76', 2, 8.6),
    ...[-40, 32].map((x) => laid(trunk, `M${x} -146H${x + 8}V-136H${x}Z`, metal, 9)),
    flap(trunk, light, 'M-48 -274Q0 -269 48 -274L43 -252Q0 -241 -43 -252Z', '#565661', 9, '#26262B'), drawn(trunk, 'M-38 -257Q0 -247 38 -257', '#7D7D89', 2, 9.6),
  ],
  // A step open to who arrives.
  legs: { width: [25, 19, 16], left: { hip: [-26, -150, 0], knee: [-30, -82, 4], foot: [-48, -15, -26], toe: -52 }, right: { hip: [28, -150, 0], knee: [44, -84, 30], foot: [40, -15, 44], toe: 16 }, shoe: 'sneaker', colors: ['#F2F2F2', rose], color: '#5C5C64', hem: { color: '#7C7C85', out: true } },
  sleeve: { color: '#2E2E35', dark: '#222227', covers: 0.84, cuff: '#565661', width: [20, 16, 10] },
  onHand: [(c) => { fill(c, 'M-9 -7L6 -8L9 -1L5 7L-8 8Z', '#5A3A28'); line(c, 'M-6 -5L0 0L-6 6M3 -6L-1 0L4 5', '#C08860', 1.8); }],
  poses: {
    neutral: { shift: 2, tilt: 3, near: rest, far: hip },
    smile: { shift: -2, tilt: 5, near: wave, far: hip },
    doubt: { shift: 3, tilt: 8, near: { elbow: [-90, -192, 40], hand: [-44, -238, 102], shape: 'closed', angle: -68 }, far: { elbow: [90, -186, 16], hand: [6, -176, 78], shape: 'closed', angle: -172 } },
    discovery: { shift: 1, tilt: -4, nod: -0.05, near: { elbow: [-102, -200, 24], hand: [-118, -244, 88], shape: 'open', angle: -108 }, far: { elbow: [104, -200, 24], hand: [118, -244, 88], shape: 'open', angle: -72 } },
    focused: { shift: 4, tilt: 5, nod: 0.05, near: { elbow: [-92, -188, 24], hand: [-40, -186, 100], shape: 'flat', angle: -8 }, far: { elbow: [90, -186, 24], hand: [40, -184, 96], shape: 'flat', angle: -172 } },
    listening: { shift: 6, tilt: 8, nod: 0.02, turn: 6, near: rest, far: hip },
    talking: { shift: 2, tilt: 2, near: ahead, far: open },
  },
  speech: [{ near: wide(62), far: hip }, { near: pocket(62), far: open }, { near: ahead, far: hip }, { near: loose(62), far: open }],
  carries: { far: { elbow: [92, -188, 18], hand: [24, -176, 80], shape: 'flat', angle: 0, tool: 'bell' } },
  motion: { seconds: 0.6, way: WAYS.breathe, arc: 16, sway: 1.8, phase: 1.9 },
};
