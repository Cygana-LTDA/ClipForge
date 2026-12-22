import { drawn, flap, laid, lit, type Ink } from '../ink.ts';
import type { MemberLook } from '../look.ts';
import { ellipse, type Volume } from '../space.ts';
import { lotus } from './lotus.ts';

const SUIT = '#202126';
const SUIT_EDGE = '#0F1013';
const LAPEL = '#2C2E36';
const WHITE = '#F5F5F6';
const BLUE = '#2F6FB5';
const BLUE_EDGE = '#1D4A7E';
const GOLD = '#D8B25A';

/** The square and the compasses, `s` units from the middle to the top. */
const emblem = (v: Volume, x: number, y: number, s: number, color: string, out: number): Ink[] => {
  const at = (a: number, b: number) => `${(x + a * s).toFixed(2)} ${(y + b * s).toFixed(2)}`;
  return [
    drawn(v, `M${at(-0.86, 0.1)}L${at(0, 0.92)}L${at(0.86, 0.1)}`, color, s * 0.26, out),
    drawn(v, `M${at(-0.62, 0.8)}L${at(0, -0.86)}L${at(0.62, 0.8)}`, color, s * 0.2, out + 0.4),
    laid(v, ellipse(x, y - s * 0.86, s * 0.2, s * 0.2, 14), color, out + 0.6),
  ];
};

/** The main character of the Lotus Squad in other clothes: dark suit, white gloves, and the collar and the apron of a Freemason. */
export const lotusMason: MemberLook = {
  ...lotus,
  trunk: [[-294, 18, 12, 14], [-286, 38, 22, 23], [-270, 61, 29, 29], [-250, 65, 33, 31], [-205, 60, 33, 31], [-160, 64, 36, 33], [-108, 71, 40, 37]],
  shoulders: [56, -262],
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(SUIT),
    laid(trunk, 'M-24 -297H24L10 -196H-10Z', WHITE, 0.8), laid(trunk, lit(light, 'M6 -297H24L10 -196H4Z'), '#000000', 1, 0.16),
    laid(trunk, 'M-6 -282H6L4 -270L8 -208L0 -194L-8 -208L-4 -270Z', '#17181C', 2.4), laid(trunk, 'M-6.4 -284H6.4L4 -271H-4Z', '#2C2E36', 3),
    laid(trunk, 'M-26 -297L0 -188L-6 -100H-190V-297Z', SUIT, 5), laid(trunk, 'M26 -297L0 -188L6 -100H190V-297Z', SUIT, 5.2), shades(5.2, 0.34, 0.12),
    flap(wide, light, 'M-20 -276L-40 -256L-30 -246L-36 -236L0 -186L-12 -246Z', LAPEL, 7, SUIT_EDGE), flap(wide, light, 'M20 -276L40 -256L30 -246L36 -236L0 -186L12 -246Z', LAPEL, 7, SUIT_EDGE),
    laid(trunk, 'M-17 -298L-1 -282L-12 -264L-23 -284ZM17 -298L1 -282L12 -264L23 -284Z', '#FFFFFF', 7.6),
    // The collar of office: two bands down to a jewel on the chest.
    ...[-1, 1].flatMap((side) => [
      flap(wide, light, `M${side * 25} -293L${side * 49} -276L${side * 9} -186L0 -200Z`, BLUE, 9, BLUE_EDGE),
      drawn(wide, `M${side * 26} -290L${side * 1.6} -201M${side * 47} -274L${side * 8} -188`, GOLD, 2, 9.8),
    ]),
    laid(trunk, ellipse(0, -188, 9.5, 9.5, 22), GOLD, 11), laid(trunk, ellipse(0, -188, 7.4, 7.4, 20), BLUE_EDGE, 11.6), ...emblem(trunk, 0, -188.4, 5, '#F4DFA2', 12),
    // The apron, with its flap down.
    laid(trunk, 'M-190 -169H190V-161H-190Z', '#E3E5E8', 7),
    flap(trunk, light, 'M-44 -166H44V-102Q0 -96 -44 -102Z', BLUE, 9, BLUE_EDGE), laid(trunk, 'M-38 -166H38V-108Q0 -102 -38 -108Z', WHITE, 9.6), laid(trunk, lit(light, 'M20 -166H38V-108Q30 -106 22 -105Z'), '#000000', 9.8, 0.1),
    laid(trunk, 'M-44 -167H44L0 -133Z', BLUE, 11), laid(trunk, 'M-34 -165H34L0 -139Z', '#FFFFFF', 11.6), ...emblem(trunk, 0, -119.5, 10.5, '#B98A2C', 11),
  ],
  back: ({ trunk, light }) => [
    drawn(trunk, 'M0 -262V-172', SUIT_EDGE, 2.4, 6), drawn(trunk, 'M-3 -158L-5 -102M3 -158L5 -102', SUIT_EDGE, 2.2, 6),
    laid(trunk, 'M-190 -169H190V-161H-190Z', '#E3E5E8', 7), laid(trunk, 'M0 -165C-10 -176 -20 -174 -19 -166C-20 -158 -10 -156 0 -165C10 -176 20 -174 19 -166C20 -158 10 -156 0 -165Z', '#FFFFFF', 8), drawn(trunk, 'M-1 -165L-9 -140M1 -165L10 -143', '#FFFFFF', 4, 8),
    flap(trunk, light, 'M-58 -286Q0 -278 58 -286L54 -262Q30 -246 0 -230Q-30 -246 -54 -262Z', BLUE, 8, BLUE_EDGE), drawn(trunk, 'M-53 -264Q-30 -249 0 -234Q30 -249 53 -264', GOLD, 2.2, 8.8),
    flap(trunk, light, 'M-46 -296Q0 -293 46 -296L42 -278Q0 -268 -42 -278Z', LAPEL, 10, SUIT_EDGE),
  ],
  legs: { ...lotus.legs, color: '#1C1D21', hem: { color: '#1C1D21', out: false } },
  sleeve: { color: SUIT, dark: '#191A1E', covers: 0.88, cuff: WHITE, width: [18.5, 14.5, 9.6] },
  marks: [],
  onHand: [],
  onWrist: [],
  gloves: { base: '#F3F4F6', shade: '#BFC3C9' },
  carries: { near: lotus.poses.talking.near },
};
