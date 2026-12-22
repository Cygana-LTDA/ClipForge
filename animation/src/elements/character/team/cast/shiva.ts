import { area, drawn, flap, inks, laid, lit, round } from '../ink.ts';
import type { ArmPose, MemberLook } from '../look.ts';
import { ellipse, hull, lens } from '../space.ts';
import { CLOTH, loose, pocket, WAYS, wide } from './kit.ts';

const { black, graphite, metal, light: clear } = CLOTH;
const rest: ArmPose = { elbow: [92, -188, -4], hand: [58, -150, 22], shape: 'hidden' };
const ahead: ArmPose = { elbow: [-94, -192, 26], hand: [-74, -208, 104], shape: 'open', angle: -40 };

export const shiva: MemberLook = {
  taller: -6,
  tall: 414,
  tones: { base: '#F0C8B0', shade: '#D6A388', deep: '#B67F66', lip: '#A9564F', iris: '#33484E' },
  head: {
    skull: [[-96, 5, 4, 10], [-91, 20, 20, 24], [-78, 35, 32, 42], [-56, 43, 37, 53], [-30, 45, 38, 57], [-6, 43, 38, 53], [14, 41, 38, 41], [30, 35, 36, 26], [42, 26, 33, 10], [50, 14, 27, -4], [54, 4, 20, -12]],
    color: '#BDA598',
    opening: 'M-42 -8C-41 -34 -35 -52 -25 -57C-14 -60 -9 -49 2 -47C14 -49 20 -60 29 -57C39 -52 45 -34 45 -8L54 6L120 14V66H-120V14L-54 6Z',
    brow: { color: '#5E4231', width: 6.4, high: 18, knit: 13 },
    eyes: { y: 1, open: 0.86 },
    mouth: { y: 38, smile: 14 },
    hoops: true,
    jaw: {
      shape: 'M-37 14C-34 30 -31 42 -25 45C-25 33 -20 25 -13 22C-7 20 -2 21 2 23C7 21 12 20 18 22C25 25 30 33 30 45C36 42 40 30 43 14C44 36 41 52 32 64C25 78 14 97 5 106C-5 97 -18 78 -26 64C-35 52 -39 36 -37 14Z',
      rings: [[8, 43, 40, 46], [22, 41, 42, 34], [36, 39, 45, 20], [52, 35, 46, 8], [66, 28, 45, 0], [80, 19, 43, -8], [94, 10, 40, -16], [106, 2, 36, -24]],
      color: '#74502F',
      clear: '#8A6039',
      plane: 'M5 48C16 50 27 46 40 30L30 62C22 78 14 92 5 104Z',
    },
    onJaw: ({ jaw }) => [drawn(jaw, 'M-14 52L-7 84M-3 60L-1 92M9 62L7 94M20 54L14 82M-25 42L-19 64M29 42L25 62', '#A87B4C', 2.4, 2.6)],
    onMouth: ({ jaw }) => [laid(jaw, 'M-26 36Q-16 18 0 24Q16 18 27 36Q13 28 0 31Q-12 28 -26 36Z', '#A8764A', 4), round(jaw.point(-12, 49, 4), 3, '#ECECEE')],
    lenses: { shape: ellipse(0, 0, 1, 1, 40), x: 20, y: 1, w: 18.5, h: 18.5, color: '#5E6268', clear: '#DDE0E4', glass: '#FFFFFF', opacity: 0.16, line: 5, bridge: -3 },
  },
  trunk: [[-274, 20, 12, 16], [-266, 42, 24, 26], [-250, 64, 33, 34], [-226, 72, 40, 38], [-190, 69, 42, 38], [-160, 65, 41, 37], [-140, 62, 38, 35]],
  shoulders: [60, -240],
  nape: -312,
  clothes: ({ trunk, wide, light, base, shades }) => [
    base(black), shades(0, 0.4, 0.11),
    flap(trunk, light, 'M-40 -186H40L50 -148Q0 -138 -50 -148Z', graphite, 5, '#101012'), drawn(trunk, 'M-40 -186L-50 -148M40 -186L50 -148', '#5A5A64', 2.2, 5.6), laid(trunk, lit(light, 'M20 -186H42L48 -160H20Z'), '#000000', 5.6, 0.22),
    flap(wide, light, 'M-52 -264C-40 -236 -16 -226 0 -226C16 -226 40 -236 52 -264C42 -278 31 -274 22 -265C12 -254 -12 -254 -21 -265C-30 -274 -42 -278 -52 -264Z', graphite, 9, '#101012'), drawn(wide, 'M-48 -262C-36 -238 -14 -230 0 -230C14 -230 36 -238 48 -262', '#54545E', 2, 10),
    ...[-22, 22].flatMap((x) => {
      const end = x < 0 ? -196 : -188;
      return [laid(trunk, ellipse(x, -240, 4.8, 4.8, 16), metal, 10), laid(trunk, ellipse(x, -240, 2, 2, 10), '#111114', 10.4), drawn(trunk, `M${x} -238V${end}`, metal, 4.4, 9), drawn(trunk, `M${x + 1} -238V${end}`, '#FFFFFF', 2.4, 10), laid(trunk, `M${x - 3.4} ${end - 2}H${x + 3.4}V${end + 9}H${x - 3.4}Z`, clear, 10)];
    }),
  ],
  behind: (bone) => {
    const ring = (rx: number, ry: number, z: number, y: number) => Array.from({ length: 40 }, (_, i) => {
      const t = (i / 40) * 2 * Math.PI;
      const [a, b] = lens(bone([Math.cos(t) * rx, y + Math.sin(t) * ry, z - Math.abs(Math.sin(t)) * 6]));
      return { x: a, y: b };
    });
    return [inks([area(hull([...ring(54, 46, -30, -284), ...ring(50, 40, -8, -276)]), graphite), area(ring(42, 34, -6, -282), '#8E1019'), area(ring(36, 26, -10, -272), '#6A0B13')])];
  },
  back: ({ trunk }) => [
    drawn(trunk, 'M-66 -222Q0 -206 66 -222', '#3A3A42', 2.4, 2), drawn(trunk, 'M0 -212V-156', '#33333A', 2.2, 2), laid(trunk, 'M-190 -153H190V-139H-190Z', graphite, 2),
    drawn(trunk, 'M-56 -151V-141M-42 -151V-141M-28 -151V-141M-14 -151V-141M0 -151V-141M14 -151V-141M28 -151V-141M42 -151V-141M56 -151V-141', '#4C4C55', 2, 2.6),
  ],
  // One foot well ahead and soft knees.
  legs: { width: [27, 23, 15], left: { hip: [-24, -152, 0], knee: [-44, -86, 34], foot: [-40, -18, 46], toe: -24 }, right: { hip: [26, -152, 0], knee: [36, -84, 2], foot: [34, -18, -30], toe: 48 }, shoe: 'boot', colors: ['#1B1B1E', '#77777D'], color: '#55555B', hem: { color: '#3A3A40', out: false } },
  sleeve: { color: black, dark: '#17171A', covers: 0.84, cuff: graphite, width: [20, 16, 10] },
  poses: {
    neutral: { shift: 3, tilt: 2, near: { elbow: [-92, -188, 4], hand: [-60, -146, 34], shape: 'loose', angle: 62 }, far: rest },
    focused: { shift: 3, tilt: 6, nod: 0.02, near: { elbow: [-90, -190, 24], hand: [-44, -190, 98], shape: 'closed', angle: -30 }, far: { elbow: [84, -186, 26], hand: [26, -180, 84], shape: 'flat', angle: -170 } },
    smile: { shift: 2, tilt: -4, near: { elbow: [-94, -196, 24], hand: [-86, -236, 92], shape: 'thumb', angle: -14 }, far: rest },
    doubt: { shift: 4, tilt: 9, near: { elbow: [-92, -194, 40], hand: [-46, -238, 104], shape: 'closed', angle: -70 }, far: { elbow: [88, -186, 14], hand: [10, -176, 78], shape: 'closed', angle: -170 } },
    discovery: { shift: 0, tilt: -3, nod: -0.05, near: { elbow: [-100, -206, 24], hand: [-96, -270, 74], shape: 'point', angle: -72 }, far: rest },
    listening: { shift: 6, tilt: 7, nod: 0.03, turn: 6, near: { elbow: [-92, -188, 4], hand: [-60, -146, 34], shape: 'loose', angle: 62 }, far: rest },
    talking: { shift: 3, tilt: 1, near: ahead, far: rest },
  },
  speech: [{ near: wide(60), far: rest }, { near: loose(60), far: rest }, { near: ahead, far: rest }, { near: pocket(60), far: rest }],
  carries: { near: { elbow: [-96, -184, 28], hand: [-88, -200, 100], shape: 'closed', angle: -104, tool: 'driver' }, far: { elbow: [84, -186, 26], hand: [20, -176, 76], shape: 'flat', angle: 0, tool: 'fan', toolSize: 0.92 } },
  motion: { seconds: 0.36, way: WAYS.strokes, sway: 0.4, phase: 0.1 },
};
