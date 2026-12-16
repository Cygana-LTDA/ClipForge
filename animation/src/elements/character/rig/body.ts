/**
 * Draws one character as a display list of SVG shapes (pure; no React).
 *
 * Look of the "2.5D" style (F6 character prototype): flat vector parts lit by
 * a fixed key light from the upper left and a brand-colored rim light from the
 * right (the Lotus glow sits in the top-right corner of the kit's background).
 * Every major part is a LIT shape: clipped to its own outline, it paints the
 * rim color, then the shade shifted left by the rim width, then the base color
 * shifted up-left, which leaves a cel-shaded crescent on the lower right and a
 * thin rim on the right edge. The shifts are screen-space vectors, so a
 * mirrored (facing left) character keeps the light coming from the same side.
 *
 * No SVG transforms and no strokes: limbs are filled capsules (a stroke under
 * 3 px would trip the layout lint on a far, small character), and every joint
 * transform is already applied to the points (geom.ts).
 */

import {
  apply,
  blob,
  capsule,
  compose,
  ellipse,
  mixHex,
  offsetPath,
  pathD,
  rotate,
  roundedPoly,
  scale,
  scaleAbout,
  transformPath,
  translate,
  type Mat,
  type Path,
  type Pt,
  type Seg,
} from './geom.ts';
import type { Look } from './looks.ts';
import { limbDir, SKELETON, type ArmPose, type HandShape, type LegPose, type Pose } from './pose.ts';

export type Shape =
  /** Clipped to `d`: each layer is painted in order inside the outline. */
  | { kind: 'lit'; id: string; d: string; layers: { d: string; color: string }[] }
  | { kind: 'fill'; d: string; color: string; opacity?: number; evenOdd?: boolean }
  /** Soft contact/cast shadow: an ellipse with the shared radial gradient. */
  | { kind: 'shadow'; cx: number; cy: number; rx: number; ry: number; opacity: number };

export interface Lighting {
  /** Rim light color (#RRGGBB), from the brand (accent / accentHi). */
  rim: string;
  /** Color shadows sink toward (#RRGGBB): the kit's background, warmed by its deep red. */
  dark: string;
  /** Key-light strength of the cel shade 0 … 1 (far, out-of-focus layers use less). */
  shade: number;
  /** Color highlights lift toward (#RRGGBB): the kit's foreground. */
  highlight: string;
}

export interface DrawInput {
  look: Look;
  pose: Pose;
  /** Screen position of the point between the feet. */
  x: number;
  y: number;
  /** Screen height of the 100 rig units, px. */
  height: number;
  /** 1 faces screen-right, −1 faces screen-left (mirrored). */
  facing: 1 | -1;
  /** Width factor 0.12 … 1 while turning around (the body narrows through the turn); 1 otherwise. */
  squeeze?: number;
  /** Brand token or #RRGGBB → #RRGGBB. */
  color: (value: string) => string;
  light: Lighting;
  /** Unique prefix of the clip-path ids of this character in the frame. */
  key: string;
}

interface Ctx {
  out: Shape[];
  root: Mat;
  px: number;
  light: Lighting;
  key: string;
  serial: number;
}

/** Screen-space shift of the base color (reveals the cel shade at the lower right), in rig units. */
const SHADE_SHIFT = { x: -1.5, y: -0.9 } as const;
/** Width of the rim light on the right edge, in rig units. */
const RIM = 0.6;

function shadeOf(ctx: Ctx, base: string): string {
  return mixHex(base, ctx.light.dark, 0.46 * ctx.light.shade);
}

function rimOf(ctx: Ctx, base: string): string {
  return mixHex(base, ctx.light.rim, 0.72);
}

/** A lit part: `local` is in the space of matrix `m`; `depth` scales the shade band (thin parts get less). */
function lit(ctx: Ctx, local: Path, m: Mat, base: string, depth = 1, glow?: Path) {
  const world = transformPath(local, m);
  const k = ctx.px;
  const rimShift = offsetPath(world, -RIM * k, 0.15 * k);
  const baseShift = offsetPath(world, SHADE_SHIFT.x * k * depth, SHADE_SHIFT.y * k * depth);
  const layers = [
    { d: pathD(world), color: rimOf(ctx, base) },
    { d: pathD(rimShift), color: shadeOf(ctx, base) },
    { d: pathD(baseShift), color: base },
  ];
  // Optional key-light bloom (head, chest): a lighter, opaque patch on the upper left gives the flat part volume.
  if (glow) layers.push({ d: pathD(transformPath(glow, m)), color: mixHex(base, ctx.light.highlight, 0.1) });
  ctx.out.push({ kind: 'lit', id: `${ctx.key}-${ctx.serial++}`, d: pathD(world), layers });
}

function fill(ctx: Ctx, local: Path, m: Mat, color: string, extra: { opacity?: number; evenOdd?: boolean } = {}) {
  ctx.out.push({ kind: 'fill', d: pathD(transformPath(local, m)), color, ...extra });
}

const add = (a: Pt, b: Pt): Pt => ({ x: a.x + b.x, y: a.y + b.y });
const mul = (a: Pt, k: number): Pt => ({ x: a.x * k, y: a.y * k });

// ---------------------------------------------------------------- limbs

interface ArmGeom {
  shoulder: Pt;
  elbow: Pt;
  wrist: Pt;
  dirFore: Pt;
}

function armGeom(shoulder: Pt, arm: ArmPose): ArmGeom {
  const upper = limbDir(arm.raise);
  const elbow = add(shoulder, mul(upper, SKELETON.upperArm));
  const dirFore = limbDir(arm.raise + arm.bend);
  const wrist = add(elbow, mul(dirFore, SKELETON.forearm));
  return { shoulder, elbow, wrist, dirFore };
}

function drawHand(ctx: Ctx, m: Mat, g: ArmGeom, shape: HandShape, skin: string, look: Look, isFar: boolean) {
  const r = SKELETON.hand;
  const center = add(g.wrist, mul(g.dirFore, r * 0.55));
  if (shape === 'phone') {
    // A dark handset held in the fist, screen glowing faintly toward the face.
    // Upright in the torso space: against the ear, or held up in front of the chest.
    const a = { x: center.x, y: center.y - 4.6 };
    const b = { x: center.x + 0.4, y: center.y + 3.6 };
    lit(ctx, capsule(a, b, 2.2, 2.2), m, mixHex(ctx.light.dark, ctx.light.highlight, 0.14), 0.5);
  }
  lit(ctx, shape === 'open' || shape === 'palm' ? ellipse(center.x, center.y, r * 1.05, r * 1.2) : ellipse(center.x, center.y, r, r), m, skin, 0.6);
  if (shape === 'point') {
    // Index finger along the forearm, thumb tucked: reads as pointing even when small.
    const base = add(center, mul(g.dirFore, r * 0.6));
    lit(ctx, capsule(base, add(base, mul(g.dirFore, 5.2)), 1.15, 1.0), m, skin, 0.4);
  }
  if (shape === 'thumb') {
    // Thumb straight up in the torso space, from the top of the fist.
    const base = { x: center.x + r * 0.2, y: center.y - r * 0.5 };
    lit(ctx, capsule(base, { x: base.x + 0.4, y: base.y - 5.4 }, 1.5, 1.3), m, skin, 0.4);
  }
  if (isFar && look.extras.includes('watch')) {
    const a = add(g.wrist, mul(g.dirFore, -2.4));
    fill(ctx, capsule(a, add(a, mul(g.dirFore, 1.6)), 2.6, 2.6), m, look.shoes);
  }
}

function drawArm(ctx: Ctx, torso: Mat, shoulder: Pt, arm: ArmPose, look: Look, top: string, skin: string, build: number, isFar: boolean) {
  const g = armGeom(shoulder, arm);
  const ru = 3.9 * build;
  const rf = 3.2 * build;
  const sleeve = look.sleeves === 'long' ? top : skin;
  // Forearm first, upper arm on top (the sleeve overlaps the elbow).
  lit(ctx, capsule(g.elbow, g.wrist, rf, rf * 0.82), torso, sleeve, 0.7);
  if (look.sleeves === 'short') {
    // Short sleeve: the cloth covers the top 60% of the upper arm, the skin shows below.
    const cuff = add(g.shoulder, mul(limbDir(arm.raise), SKELETON.upperArm * 0.52));
    lit(ctx, capsule(cuff, g.elbow, ru * 0.9, rf), torso, skin, 0.7);
    lit(ctx, capsule(g.shoulder, cuff, ru * 1.12, ru * 1.1), torso, top, 0.8);
  } else {
    lit(ctx, capsule(g.shoulder, g.elbow, ru, rf * 1.02), torso, top, 0.8);
  }
  drawHand(ctx, torso, g, arm.hand, skin, look, isFar);
}

function drawLeg(ctx: Ctx, root: Mat, hip: Pt, leg: LegPose, bottom: string, shoes: string, build: number) {
  const knee0 = add(hip, mul(limbDir(leg.swing), SKELETON.thigh));
  const ankle0 = add(knee0, mul(limbDir(leg.swing - leg.bend), SKELETON.shin));
  const knee = { x: knee0.x, y: knee0.y - leg.lift * 0.5 };
  const ankle = { x: ankle0.x, y: Math.min(ankle0.y, -2.5) - leg.lift };
  lit(ctx, capsule(knee, ankle, 4.5 * build, 3.7 * build), root, bottom, 0.8);
  lit(ctx, capsule(hip, knee, 5.3 * build, 4.6 * build), root, bottom, 0.9);
  // Shoe: heel under the ankle, toe forward (+x).
  const sole = ankle.y + 2.5;
  lit(ctx, roundedPoly([{ x: ankle.x - 3.2, y: sole - 4.6 }, { x: ankle.x + 3.4, y: sole - 4.4 }, { x: ankle.x + 7.6, y: sole - 1.8 }, { x: ankle.x + 7.6, y: sole }, { x: ankle.x - 3.4, y: sole }], 1.6), root, shoes, 0.5);
}

// ---------------------------------------------------------------- torso and outfit

function torsoOutline(build: number): Seg[] {
  const b = (x: number) => x * build;
  return roundedPoly(
    [
      { x: b(-12.8), y: -22.6 },
      { x: b(-7), y: -27.4 },
      { x: b(8.4), y: -27.8 },
      { x: b(13.6), y: -23 },
      { x: b(11.8), y: -5 },
      { x: b(11), y: 2.8 },
      { x: b(-10.2), y: 2.8 },
      { x: b(-11.2), y: -5 },
    ],
    6,
  );
}

function drawOutfit(ctx: Ctx, torso: Mat, look: Look, c: (v: string) => string, build: number) {
  const top = c(look.top);
  const detail = c(look.detail);
  const b = (x: number) => x * build;
  lit(ctx, torsoOutline(build), torso, top, 1.1, ellipse(-4.5 * build, -19, 6.5 * build, 6));
  const darker = mixHex(top, ctx.light.dark, 0.35);
  switch (look.outfit) {
    case 'shirt':
    case 'polo': {
      // Collar wings and the button placket, slightly toward the facing side (three-quarter view).
      fill(ctx, roundedPoly([{ x: -4.6, y: -27 }, { x: 1.2, y: -26.6 }, { x: -0.6, y: -21.6 }], 0.8), torso, mixHex(detail, top, 0.3));
      fill(ctx, roundedPoly([{ x: 1.2, y: -26.6 }, { x: 7.2, y: -27.2 }, { x: 3.4, y: -21.8 }], 0.8), torso, mixHex(detail, top, 0.5));
      fill(ctx, capsule({ x: 1.5, y: -22 }, { x: 1.9, y: look.outfit === 'polo' ? -14 : 0 }, 0.45, 0.45), torso, darker);
      if (look.outfit === 'shirt') fill(ctx, roundedPoly([{ x: b(4.4), y: -17.5 }, { x: b(9.4), y: -17.8 }, { x: b(9.2), y: -12.6 }, { x: b(4.6), y: -12.4 }], 1), torso, darker);
      break;
    }
    case 'tee':
      fill(ctx, capsule({ x: -3.4, y: -26.2 }, { x: 5.8, y: -26.4 }, 1.1, 1.1), torso, darker);
      break;
    case 'hoodie': {
      // Hood folded behind the neck, front pocket and the two strings.
      fill(ctx, roundedPoly([{ x: -7.8, y: -28.4 }, { x: 9.6, y: -28.8 }, { x: 7.2, y: -24 }, { x: -5.4, y: -23.8 }], 2.4), torso, mixHex(top, detail, 0.25));
      lit(ctx, roundedPoly([{ x: b(-6.8), y: -9.2 }, { x: b(9.4), y: -9.4 }, { x: b(10.4), y: -1 }, { x: b(-7.8), y: -1 }], 2.2), torso, mixHex(top, ctx.light.highlight, 0.06), 0.5);
      fill(ctx, capsule({ x: -1.6, y: -24.4 }, { x: -2.2, y: -16.8 }, 0.5, 0.5), torso, detail);
      fill(ctx, capsule({ x: 4.2, y: -24.6 }, { x: 4.6, y: -17.2 }, 0.5, 0.5), torso, detail);
      break;
    }
    case 'apron': {
      // Apron over the shirt: bib from the chest down over the thighs, neck strap, pocket seam.
      fill(ctx, roundedPoly([{ x: -4.2, y: -27 }, { x: 1.2, y: -26.6 }, { x: -0.8, y: -22 }], 0.8), torso, mixHex(top, ctx.light.highlight, 0.4));
      fill(ctx, roundedPoly([{ x: 1.2, y: -26.6 }, { x: 6.8, y: -27 }, { x: 3.2, y: -22 }], 0.8), torso, mixHex(top, ctx.light.highlight, 0.2));
      fill(ctx, capsule({ x: -4.6, y: -21 }, { x: -3.2, y: -27.2 }, 0.7, 0.7), torso, detail);
      fill(ctx, capsule({ x: 7.4, y: -21.2 }, { x: 5.6, y: -27.4 }, 0.7, 0.7), torso, detail);
      lit(ctx, roundedPoly([{ x: b(-7.6), y: -21.4 }, { x: b(9.4), y: -21.6 }, { x: b(9.4), y: -8 }, { x: b(11.6), y: -7 }, { x: b(12), y: 16 }, { x: b(-10.4), y: 16 }, { x: b(-10), y: -7 }, { x: b(-7.6), y: -8 }], 2.2), torso, detail, 1);
      fill(ctx, capsule({ x: b(-6), y: 4 }, { x: b(8.6), y: 4 }, 0.42, 0.42), torso, mixHex(detail, ctx.light.dark, 0.4));
      break;
    }
    case 'jacket': {
      // Open jacket: the inner shirt shows in a V.
      fill(ctx, roundedPoly([{ x: -2.4, y: -26.8 }, { x: 5.8, y: -27 }, { x: 2.4, y: -4 }], 1.2), torso, detail);
      fill(ctx, capsule({ x: 2.6, y: -24 }, { x: 2.2, y: 1.8 }, 0.55, 0.55), torso, darker);
      break;
    }
  }
  if (look.extras.includes('lanyard')) {
    fill(ctx, capsule({ x: -3.2, y: -26 }, { x: 1.4, y: -13 }, 0.42, 0.42), torso, c('accent'));
    fill(ctx, capsule({ x: 6, y: -26.2 }, { x: 1.6, y: -13 }, 0.42, 0.42), torso, c('accent'));
    lit(ctx, roundedPoly([{ x: -0.8, y: -13.4 }, { x: 4, y: -13.4 }, { x: 4, y: -7.4 }, { x: -0.8, y: -7.4 }], 0.8), torso, c('fg'), 0.3);
  }
  if (look.extras.includes('badge')) {
    lit(ctx, roundedPoly([{ x: b(4.8), y: -17 }, { x: b(9.6), y: -17.2 }, { x: b(9.6), y: -14.6 }, { x: b(4.8), y: -14.4 }], 0.6), torso, c('fg'), 0.3);
  }
  if (look.extras.includes('toolbelt')) {
    lit(ctx, roundedPoly([{ x: b(-10.8), y: -3.4 }, { x: b(11.6), y: -3.6 }, { x: b(11.6), y: 1.2 }, { x: b(-10.8), y: 1.4 }], 1), torso, c('bg'), 0.4);
    lit(ctx, roundedPoly([{ x: b(5.2), y: -2 }, { x: b(11), y: -2.2 }, { x: b(10.6), y: 6.2 }, { x: b(5.6), y: 6.4 }], 1.2), torso, mixHex(c('graphite'), ctx.light.highlight, 0.08), 0.5);
    // Screwdriver handle sticking out of the pouch: the one brand-red spot of the technician.
    lit(ctx, capsule({ x: b(7.4), y: -2.4 }, { x: b(8.2), y: -7.4 }, 0.95, 0.85), torso, c('accent'), 0.4);
  }
}

// ---------------------------------------------------------------- head

function headOutline(cx: number, cy: number, rx: number, ry: number, turn: number): Seg[] {
  const chinX = cx + 1.6 * turn;
  return blob([
    { x: cx, y: cy - ry },
    { x: cx + rx * 0.76, y: cy - ry * 0.72 },
    { x: cx + rx, y: cy - 0.6 },
    { x: cx + rx * 0.82 + turn * 0.6, y: cy + ry * 0.6 },
    { x: chinX, y: cy + ry },
    { x: cx - rx * 0.86, y: cy + ry * 0.56 },
    { x: cx - rx, y: cy - 0.4 },
    { x: cx - rx * 0.78, y: cy - ry * 0.72 },
  ]);
}

function hairTop(cx: number, cy: number, rx: number, ry: number, fx: number, style: Look['hairStyle']): Seg[] | null {
  if (style === 'bald') return null;
  const puff = style === 'curly' ? 1.18 : style === 'crop' ? 1.03 : 1.08;
  const hairline = style === 'side' || style === 'long' ? 5.2 : 6.2;
  const pts: Pt[] = [
    { x: cx - rx * 1.05, y: cy + 1.2 },
    { x: cx - rx * 1.1 * puff, y: cy - 5.5 },
    { x: cx - rx * 0.62 * puff, y: cy - ry * 1.04 * puff },
    { x: cx + 2, y: cy - ry * 1.1 * puff },
    { x: cx + rx * 0.86 * puff, y: cy - ry * 0.82 * puff },
    { x: cx + rx * 1.02, y: cy - 4.6 },
    { x: fx + 2.6, y: cy - hairline + (style === 'side' ? 1.4 : 0) },
    { x: fx - 3.4, y: cy - hairline - 0.8 },
    { x: cx - rx * 0.55, y: cy - 4.2 },
    { x: cx - rx * 0.78, y: cy + 0.4 },
  ];
  if (style === 'curly') {
    // Bumpy outline: every outer point pushed out a little more, alternately.
    return blob(pts.map((p, i) => (i >= 1 && i <= 5 && i % 2 === 0 ? { x: cx + (p.x - cx) * 1.06, y: cy + (p.y - cy) * 1.06 } : p)), 1.2);
  }
  return blob(pts);
}

function drawHead(ctx: Ctx, head: Mat, look: Look, pose: Pose, c: (v: string) => string) {
  const skin = look.skin;
  const hair = look.hair;
  const { headRx: rx, headRy: ry } = SKELETON;
  const { x: cx, y: cy } = SKELETON.headCenter;
  const turn = Math.max(-0.7, Math.min(1, 0.32 + pose.headTurn));
  const ang = turn * 1.05;
  const at = (offset: number, k = 1) => cx + rx * k * Math.sin(ang + offset);
  const fx = at(0, 0.98);
  const face = pose.face;

  // Neck (in the head space so it follows the tilt), darker: the head shades it.
  lit(ctx, capsule({ x: 0.2, y: 0.8 }, { x: 0.6, y: -5.2 }, 3.5, 3.4), head, mixHex(skin, ctx.light.dark, 0.3), 0.6);

  // Back hair (long, bun) behind the head.
  if (look.hairStyle === 'long') {
    lit(ctx, blob([{ x: cx - rx * 1.08, y: cy - 4 }, { x: cx - rx * 0.4, y: cy - ry * 1.05 }, { x: cx + rx * 0.7, y: cy - ry * 0.7 }, { x: cx + rx * 0.5, y: cy + ry * 1.5 }, { x: cx - rx * 1.2, y: cy + ry * 1.6 }]), head, hair, 0.9);
  }
  if (look.hairStyle === 'bun') {
    lit(ctx, ellipse(cx - rx * 0.7, cy - ry * 0.98, 4.4, 4.2), head, hair, 0.7);
  }

  // Ear on the back side of the three-quarter view.
  const earX = at(-Math.PI / 2, 0.97);
  lit(ctx, ellipse(earX, cy + 0.8, 2.1, 3.1), head, skin, 0.5);
  fill(ctx, ellipse(earX + 0.3, cy + 0.9, 0.9, 1.6), head, mixHex(skin, ctx.light.dark, 0.35));

  lit(ctx, headOutline(cx, cy, rx, ry, turn), head, skin, 1, ellipse(cx - 3.4, cy - 4.2, rx * 0.55, ry * 0.5));

  // Beard under the features, mustache above the mouth.
  if (look.extras.includes('beard')) {
    lit(ctx, blob([{ x: cx - rx * 0.92, y: cy + 1 }, { x: fx - 2, y: cy + 4.2 }, { x: fx + 4, y: cy + 4 }, { x: cx + rx * 0.86, y: cy + 2 }, { x: cx + rx * 0.7, y: cy + ry * 0.75 }, { x: fx + 1, y: cy + ry * 1.08 }, { x: cx - rx * 0.6, y: cy + ry * 0.8 }]), head, hair, 0.6);
  }

  // Eyes: dark ovals with a catch light, foreshortened on the far side; blink by squashing.
  const eyeY = cy - 0.5 + face.gazeY * 0.35;
  for (const side of [-1, 1] as const) {
    const offset = side * 0.4;
    const ex = at(offset, 0.95) + face.gazeX * 0.4;
    const fore = Math.max(0.35, Math.cos(ang + offset));
    const open = Math.max(0, face.open);
    const rxE = 1.45 * fore;
    if (open < 0.18) {
      fill(ctx, capsule({ x: ex - rxE * 1.1, y: eyeY + 0.4 }, { x: ex + rxE * 1.1, y: eyeY + 0.4 }, 0.38, 0.38), head, c('bg'));
    } else {
      const ryE = 1.95 * Math.min(1.25, open);
      fill(ctx, ellipse(ex, eyeY, rxE, ryE), head, c('bg'));
      fill(ctx, ellipse(ex + 0.5 * fore, eyeY - ryE * 0.38, 0.48 * fore, 0.48), head, c('fg'));
    }
    // Brow: inner end toward the face center; slant raises (worried) or drops (annoyed) it.
    const inner = side === -1 ? 1 : -1;
    const by = eyeY - 3.6 - face.brow * 0.9;
    const innerPt = { x: ex + inner * 1.7 * fore, y: by - face.browSlant * 0.9 };
    const outerPt = { x: ex - inner * 1.8 * fore, y: by + face.browSlant * 0.35 + 0.2 };
    fill(ctx, capsule(innerPt, outerPt, 0.62, 0.5), head, mixHex(hair, c('bg'), 0.25));
  }

  // Nose: a small shade wedge on the far side of the face center.
  const nx = at(0.12, 1.02);
  fill(ctx, blob([{ x: nx - 0.4, y: cy - 0.2 }, { x: nx + 1.5, y: cy + 2.7 }, { x: nx - 0.4, y: cy + 3.2 }]), head, mixHex(skin, ctx.light.dark, 0.28));

  if (look.extras.includes('mustache')) {
    lit(ctx, blob([{ x: fx - 3.2, y: cy + 4.6 }, { x: fx - 0.6, y: cy + 3.6 }, { x: fx + 2.6, y: cy + 3.8 }, { x: fx + 3.8, y: cy + 5 }, { x: fx + 0.4, y: cy + 4.8 }]), head, hair, 0.4);
  }

  // Mouth: one closed shape from corner to corner; opening and curve are pose numbers (lip flap, smile, frown).
  const mx = at(0.04, 0.96);
  const my = cy + 5.6;
  const w = 3.9 * Math.max(0.55, Math.cos(ang)) * (1 + face.mouth * 0.18);
  const o = Math.max(0, Math.min(1, face.mouth));
  const lift = face.smile * 0.75;
  const left = { x: mx - w / 2, y: my - lift };
  const right = { x: mx + w / 2, y: my - lift };
  const topY = my - 0.25 - o * 0.7;
  const botY = my + 0.5 + o * 2.6 + face.smile * 0.35;
  const mouth: Seg[] = [
    { op: 'M', p: left },
    { op: 'C', c1: { x: left.x + w * 0.25, y: topY }, c2: { x: right.x - w * 0.25, y: topY }, p: right },
    { op: 'C', c1: { x: right.x - w * 0.15, y: botY }, c2: { x: left.x + w * 0.15, y: botY }, p: left },
    { op: 'Z' },
  ];
  fill(ctx, mouth, head, mixHex(c('bg'), c('accentDeep'), 0.3));
  if (o > 0.35) fill(ctx, ellipse(mx, botY - 0.9 - o * 0.2, w * 0.24, 0.6 + o * 0.25), head, mixHex(c('accentHi'), skin, 0.45));

  // Hair on top (cap replaces most of it).
  const hairPath = hairTop(cx, cy, rx, ry, fx, look.hairStyle);
  if (hairPath && !look.extras.includes('cap')) lit(ctx, hairPath, head, hair, 0.9);
  if (look.extras.includes('cap')) {
    // Side hair under the cap, the crown, then the visor pointing where the face points.
    if (look.hairStyle !== 'bald') lit(ctx, blob([{ x: cx - rx * 1.04, y: cy + 1 }, { x: cx - rx * 1.08, y: cy - 5 }, { x: cx - rx * 0.6, y: cy - 6.4 }, { x: cx - rx * 0.62, y: cy - 1 }]), head, hair, 0.6);
    const capColor = c(look.detail);
    lit(ctx, blob([{ x: cx - rx * 1.08, y: cy - 4.2 }, { x: cx - rx * 0.7, y: cy - ry * 1.08 }, { x: cx + 1.5, y: cy - ry * 1.16 }, { x: cx + rx * 0.9, y: cy - ry * 0.8 }, { x: cx + rx * 1.06, y: cy - 4.8 }]), head, capColor, 0.9);
    lit(ctx, blob([{ x: cx + rx * 0.2, y: cy - 6.4 }, { x: fx + 9.6 * Math.max(0.3, turn), y: cy - 5.6 }, { x: fx + 10.4 * Math.max(0.3, turn), y: cy - 4.2 }, { x: cx + rx * 0.4, y: cy - 3.9 }]), head, mixHex(capColor, ctx.light.dark, 0.25), 0.4);
    fill(ctx, ellipse(cx + 1.4, cy - ry * 0.82, 1.5, 1.2), head, c('accent'));
  }

  if (look.extras.includes('glasses')) {
    // Frames as rings (even-odd fill), so nothing is a thin stroke.
    const ring = (ex: number, fore: number): Seg[] => [
      ...roundedPoly([{ x: ex - 2.6 * fore, y: eyeY - 2.2 }, { x: ex + 2.6 * fore, y: eyeY - 2.2 }, { x: ex + 2.6 * fore, y: eyeY + 2.1 }, { x: ex - 2.6 * fore, y: eyeY + 2.1 }], 1.2),
      ...roundedPoly([{ x: ex - 1.95 * fore, y: eyeY - 1.55 }, { x: ex + 1.95 * fore, y: eyeY - 1.55 }, { x: ex + 1.95 * fore, y: eyeY + 1.45 }, { x: ex - 1.95 * fore, y: eyeY + 1.45 }], 0.8),
    ];
    const near = at(-0.4, 0.95);
    const far = at(0.4, 0.95);
    fill(ctx, [...ring(near, Math.max(0.4, Math.cos(ang - 0.4))), ...ring(far, Math.max(0.4, Math.cos(ang + 0.4)))], head, c('bg'), { evenOdd: true });
    fill(ctx, capsule({ x: near + 2.4, y: eyeY - 0.6 }, { x: far - 2, y: eyeY - 0.6 }, 0.4, 0.4), head, c('bg'));
  }

  if (look.extras.includes('headset')) {
    // Band over the head, ear cup on the visible ear, boom toward the mouth.
    const band = c('bg');
    if (!look.extras.includes('cap')) fill(ctx, capsule({ x: earX - 0.4, y: cy - 1 }, { x: cx + 0.4, y: cy - ry * 1.14 }, 0.85, 0.85), head, band);
    lit(ctx, ellipse(earX, cy + 0.8, 2.6, 3.3), head, mixHex(band, ctx.light.highlight, 0.12), 0.5);
    fill(ctx, capsule({ x: earX + 0.8, y: cy + 3.4 }, { x: mx - w * 0.5 - 1, y: my + 0.4 }, 0.5, 0.5), head, band);
    fill(ctx, ellipse(mx - w * 0.5 - 1, my + 0.4, 0.9, 0.9), head, c('accent'));
  }
}

// ---------------------------------------------------------------- character

/**
 * The character's display list, back to front: contact shadow, far arm, legs,
 * torso and outfit, head, near arm (in front, so a hand can reach the face).
 */
export function drawCharacter(input: DrawInput): Shape[] {
  const { look, pose, color } = input;
  const unit = input.height / 100;
  const stretch = Math.max(0.6, pose.stretch);
  const root = compose(
    compose(translate(input.x, input.y), scale(input.facing * unit * (input.squeeze ?? 1), unit)),
    compose(translate(pose.dx, pose.dy), scaleAbout(1 / Math.sqrt(stretch), stretch, { x: 0, y: 0 })),
  );
  const ctx: Ctx = { out: [], root, px: unit, light: input.light, key: input.key, serial: 0 };
  const resolved: Look = { ...look, top: color(look.top), detail: color(look.detail), bottom: color(look.bottom), shoes: color(look.shoes) };
  const build = look.build;

  // Contact shadow on the ground (does not lift with a hop: it shrinks instead).
  const lift = Math.max(0, -pose.dy);
  const ground = apply(compose(translate(input.x, input.y), scale(input.facing * unit, unit)), { x: pose.dx + 1, y: 0 });
  const shrink = 1 / (1 + lift * 0.05);
  ctx.out.push({ kind: 'shadow', cx: ground.x, cy: ground.y, rx: 17 * unit * build * shrink, ry: 3.2 * unit * shrink, opacity: 0.62 * shrink });

  const torso = compose(root, compose(translate(SKELETON.hip.x, SKELETON.hip.y), rotate(pose.lean)));
  const head = compose(torso, compose(translate(SKELETON.neck.x, SKELETON.neck.y), rotate(pose.headTilt)));
  const shoulderFar = { x: SKELETON.shoulderFar.x * build, y: SKELETON.shoulderFar.y };
  const shoulderNear = { x: SKELETON.shoulderNear.x * build, y: SKELETON.shoulderNear.y };

  drawArm(ctx, torso, shoulderFar, pose.far, resolved, resolved.top, look.skin, build, true);
  // Pelvis band: the trousers' top under the shirt.
  lit(ctx, roundedPoly([{ x: -10.4 * build, y: -46 }, { x: 11 * build, y: -46 }, { x: 11 * build, y: -37 }, { x: -10.6 * build, y: -37 }], 3), root, resolved.bottom, 0.8);
  drawLeg(ctx, root, { x: SKELETON.legFar.x * build, y: SKELETON.legFar.y }, pose.legFar, mixHex(resolved.bottom, input.light.dark, 0.15), resolved.shoes, build);
  drawLeg(ctx, root, { x: SKELETON.legNear.x * build, y: SKELETON.legNear.y }, pose.legNear, resolved.bottom, resolved.shoes, build);
  drawOutfit(ctx, torso, look, color, build);
  drawHead(ctx, head, look, pose, color);
  drawArm(ctx, torso, shoulderNear, pose.near, resolved, resolved.top, look.skin, build, false);
  return ctx.out;
}

/** Screen point of a rig point (units, facing +x) of a character drawn with `input` (for anchoring bubbles, props). */
export function rigToScreen(input: Pick<DrawInput, 'x' | 'y' | 'height' | 'facing'>, p: Pt): Pt {
  const unit = input.height / 100;
  return apply(compose(translate(input.x, input.y), scale(input.facing * unit, unit)), p);
}
