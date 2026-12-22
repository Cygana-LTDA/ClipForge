import { area, drawn, flap, inks, laid, lit } from '../ink.ts';
import type { MemberLook } from '../look.ts';
import { ellipse, hull, lens, type Flat } from '../space.ts';
import { CLOTH } from './kit.ts';
import { shiva } from './shiva.ts';

const YELLOW = '#EBC033';
const SEAM = '#A67C12';
const SQUARE: Flat = [[-0.72, -0.86], [0.72, -0.86], [0.94, -0.72], [1, -0.3], [0.96, 0.25], [0.78, 0.76], [0.42, 1], [-0.42, 1], [-0.78, 0.76], [-0.96, 0.25], [-1, -0.3], [-0.94, -0.72]];

/** The main character of Shiva Labs in other clothes: the same face, body and way of moving. */
export const shivaChemist: MemberLook = {
  ...shiva,
  head: { ...shiva.head, lenses: { shape: SQUARE, x: 20, y: 1, w: 19, h: 14.5, color: '#17171A', glass: '#1B1D22', opacity: 0.72, line: 3.6, bridge: -7 } },
  clothes: ({ trunk, wide, light, base, shades }) => [
    // Its own shade: black over yellow turns green.
    base(YELLOW), area(light > 0 ? trunk.shell(trunk.top, trunk.bottom, 0, 0, 0.26) : trunk.shell(trunk.top, trunk.bottom, 0, 0.74, 1), '#B9801A', 0.55), shades(0, 0, 0.3),
    laid(trunk, 'M-5 -270H5V-138H-5Z', '#D3A722', 1.4), drawn(trunk, 'M0 -262V-139', '#5C5F66', 3, 2), drawn(trunk, 'M-9 -262V-139M9 -262V-139', SEAM, 1.6, 2),
    drawn(trunk, 'M-90 -170Q0 -160 90 -170', SEAM, 3, 1.6), laid(trunk, lit(light, 'M16 -222C34 -206 34 -184 22 -166H60V-240Z'), '#000000', 1, 0.1),
    ...[-50, 24].map((x) => flap(trunk, light, `M${x} -214H${x + 26}V-188H${x}Z`, '#F2CC4C', 5, SEAM)), ...[-50, 24].map((x) => laid(trunk, `M${x} -215H${x + 26}V-207H${x}Z`, '#D3A722', 5.6)),
    flap(wide, light, 'M-52 -262C-40 -238 -16 -230 0 -230C16 -230 40 -238 52 -262C42 -277 31 -273 22 -264C12 -254 -12 -254 -21 -264C-30 -273 -42 -277 -52 -262Z', '#F2CC4C', 9, SEAM), drawn(wide, 'M-47 -260C-36 -241 -14 -235 0 -235C14 -235 36 -241 47 -260', SEAM, 1.8, 10),
  ],
  back: ({ trunk }) => [
    drawn(trunk, 'M-68 -222Q0 -206 68 -222', SEAM, 2.6, 3), drawn(trunk, 'M0 -212V-172', SEAM, 2.2, 3), laid(trunk, 'M-190 -172Q0 -162 190 -172V-160Q0 -150 -190 -160Z', '#D3A722', 3),
    drawn(trunk, 'M-52 -168V-158M-36 -166V-156M-20 -165V-155M-4 -164V-154M12 -164V-154M28 -165V-155M44 -167V-157', SEAM, 2, 3.6),
  ],
  behind: (bone) => {
    const ring = (rx: number, ry: number, z: number, y: number) => Array.from({ length: 40 }, (_, i) => {
      const t = (i / 40) * 2 * Math.PI;
      const [a, b] = lens(bone([Math.cos(t) * rx, y + Math.sin(t) * ry, z - Math.abs(Math.sin(t)) * 6]));
      return { x: a, y: b };
    });
    return [inks([area(hull([...ring(54, 44, -30, -284), ...ring(50, 38, -8, -276)]), '#D9AE26'), area(ring(42, 32, -6, -282), '#A67C12'), area(ring(36, 24, -10, -272), '#7C5C0C')])];
  },
  legs: { ...shiva.legs, colors: ['#26262A', '#6E7076'], color: '#DDB22B', hem: { color: '#B98E18', out: true } },
  sleeve: { color: YELLOW, dark: '#D3A722', covers: 0.88, cuff: '#B98E18', width: [21, 17, 11] },
  gloves: { base: '#3F86A8', shade: '#2A6480' },
  carries: { near: { elbow: [-96, -186, 28], hand: [-82, -204, 102], shape: 'closed', angle: -8, tool: 'flask' } },
};

export const shivaCoat: MemberLook = {
  ...shivaChemist,
  head: { ...shiva.head, lenses: { shape: SQUARE, x: 20, y: 1, w: 18.5, h: 14.5, color: '#5E6268', clear: '#DDE0E4', glass: '#FFFFFF', opacity: 0.18, line: 4.4, bridge: -6 } },
  trunk: [[-274, 20, 12, 16], [-266, 42, 24, 26], [-250, 64, 33, 34], [-226, 71, 39, 38], [-190, 68, 40, 37], [-150, 69, 41, 38], [-104, 75, 43, 40]],
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(CLOTH.black), drawn(trunk, 'M-22 -262Q0 -240 22 -262', CLOTH.graphite, 4, 1),
    laid(trunk, 'M-30 -276L-4 -186L-7 -99H-190V-276Z', '#F1F2F3', 6), laid(trunk, 'M30 -276L-4 -186L-7 -99H190V-276Z', '#F1F2F3', 6.4), shades(6.4, 0.2, 0.5),
    drawn(trunk, 'M-4 -186L-7 -100', '#A9ACB2', 2.4, 7), ...[-174, -152, -130].map((y) => laid(trunk, ellipse(4, y, 3.2, 3.2, 14), '#8E9096', 7.6)),
    flap(trunk, light, 'M26 -218H52V-190H26Z', '#FFFFFF', 9, '#A9ACB2'), laid(trunk, 'M32 -230H36V-212H32Z', CLOTH.red, 9.6), laid(trunk, 'M40 -227H44V-212H40Z', '#26262B', 9.6),
    ...[-56, 24].map((x) => flap(trunk, light, `M${x} -150H${x + 32}V-118H${x}Z`, '#F8F8F9', 9, '#A9ACB2')),
    flap(wide, light, 'M-26 -280L-50 -258L-38 -240L-44 -232L-4 -184L-16 -250Z', '#FFFFFF', 11, '#A9ACB2'), flap(wide, light, 'M26 -280L50 -258L38 -240L44 -232L-4 -184L14 -250Z', '#FFFFFF', 11, '#A9ACB2'),
  ],
  back: ({ trunk }) => [drawn(trunk, 'M0 -276V-150', '#C3C6CB', 2.4, 7), drawn(trunk, 'M-3 -150L-4 -102M3 -150L4 -102', '#A9ACB2', 2.2, 7), laid(trunk, 'M-40 -182H40V-172H-40Z', '#E2E4E7', 7)],
  behind: () => [],
  legs: { ...shiva.legs, color: '#4A4A51' },
  sleeve: { color: '#F1F2F3', dark: '#D5D7DB', covers: 0.88, cuff: '#C9CCD1', width: [20, 16, 10.5] },
};
