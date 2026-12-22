/** A main character put together: legs, trunk, arms and head on their bones, painted from the farthest to the nearest. */
import type { Ctx } from '../client/cast/canvas.ts';
import { head, type Expression } from './head.ts';
import { area, inks, inside, round, shades, tube, type Ink, type Light } from './ink.ts';
import { arm, leg } from './limbs.ts';
import type { ArmPose, Leg, MemberLook, TrunkParts } from './look.ts';
import { behindOf, ellipse, hull, lens, plus, RAD, turnX, turnY, turnZ, volume, type Bone, type Dot, type V3 } from './space.ts';

/** The figure at a moment. Angles in degrees, `nod` in radians; the arms are the left and the right of the drawing. */
export interface Stance {
  /** Turn of the trunk; positive shows the right of the drawing. */
  turn: number;
  /** Turn of the head, from the same zero. */
  look: number;
  shift: number;
  tilt: number;
  nod: number;
  lean: number;
  /** The trunk goes up and down with it, units. */
  breath: number;
  expression: Expression;
  left: ArmPose;
  right: ArmPose;
  /** On its own feet, when a scene moves it; without it, the legs of its look. */
  steps?: Steps;
}
export interface Steps {
  /** Where the hips look, degrees; the trunk may turn a little from them. */
  heading: number;
  /** The hips from their place at rest, in their own space, and the trunk ahead over them, degrees. */
  hips: V3;
  bend: number;
  legs: readonly [Leg, Leg];
}

const HIPS = 150;
const at = (p: V3): Dot => {
  const [x, y, k] = lens(p);
  return { x, y, k, seen: true };
};

/** From the space of the trunk to the one of the figure. */
export type Trunk = Pick<Stance, 'turn' | 'lean' | 'breath' | 'steps'>;
const hipsOf = ({ taller }: MemberLook, { breath, steps }: Trunk): V3 => plus([0, -HIPS * (1 + taller / HIPS) + breath, 0], steps ? turnY(steps.hips, steps.heading * RAD) : [0, 0, 0]);
export function trunkBone(look: MemberLook, stance: Trunk): Bone {
  const hips = hipsOf(look, stance);
  const { turn, lean, steps } = stance;
  const bend = -(steps?.bend ?? 0) * RAD;
  return ([x, y, z]) => plus(turnY(turnX(turnZ([x, y + HIPS, z], lean * RAD), bend), turn * RAD), hips);
}
/** Back from the space of the figure to the one of the trunk. */
export function trunkFrom(look: MemberLook, stance: Trunk): Bone {
  const [hx, hy, hz] = hipsOf(look, stance);
  const { turn, lean, steps } = stance;
  return ([x, y, z]) => plus(turnZ(turnX(turnY([x - hx, y - hy, z - hz], -turn * RAD), (steps?.bend ?? 0) * RAD), -lean * RAD), [0, -HIPS, 0]);
}

/** Paints an ink as a flat shade on what is under it: the shadow an arm throws on the trunk. `sheet` gives a clean canvas. */
export type Sheet = (name: string, width: number, height: number) => Ctx;
const thrown = (ink: Ink, on: readonly Dot[], light: Light, sheet: Sheet): Ink => inside(on, (c) => {
  const { width, height } = c.canvas;
  const { a, b, c: k, d, e, f } = c.getTransform();
  const flat = sheet('thrown', width, height);
  flat.setTransform(a, b, k, d, e, f);
  ink(flat);
  flat.setTransform(1, 0, 0, 1, 0, 0);
  flat.globalCompositeOperation = 'source-in';
  flat.fillStyle = '#000000';
  flat.fillRect(0, 0, width, height);
  flat.globalCompositeOperation = 'source-over';
  c.save();
  c.setTransform(1, 0, 0, 1, -9 * light * a, 12 * d);
  c.globalAlpha = 0.26;
  c.drawImage(flat.canvas, 0, 0);
  c.restore();
});

export function figure(look: MemberLook, stance: Stance, light: Light, sheet: Sheet): Ink {
  const { trunk: rings, shoulders, legs, tones } = look;
  const grown = 1 + look.taller / HIPS;
  const { steps } = stance;
  const heading = (steps?.heading ?? 0) * RAD;
  const below: Bone = steps ? (p) => turnY(p, heading) : ([x, y, z]) => turnY([x, y * grown, z], stance.turn * 0.45 * RAD);
  const trunk = trunkBone(look, stance);
  const nape = trunk([0, look.nape + 26, 4]);
  const headBone: Bone = (p) => plus(plus(turnY(turnZ(turnX(p, stance.nod), stance.tilt * RAD), stance.look * RAD), nape), steps ? plus([stance.shift, -38, 0], turnY([0, 0, 6], stance.look * RAD)) : [stance.shift, -38, 6]);
  const turn = stance.turn * RAD;
  const body = volume(rings, trunk, turn);
  // On the lowest rings the neck narrows and the edge of a collar would break: collars lie on wide shoulders.
  const broad = shoulders[0] + 2;
  const wideRings = rings.map((ring) => (ring[0] < shoulders[1] - 4 ? [ring[0], Math.max(ring[1], broad), Math.max(ring[2], 28), Math.max(ring[3], 28)] as const : ring));
  const wide = volume(wideRings, trunk, turn);
  const { top, bottom } = body;

  const rear = Math.abs(stance.turn) > 100;
  const both = (steps?.legs ?? [legs.left, legs.right]).map((one) => ({ one, depth: lens(below(one.foot))[3] + (steps ? lens(below(one.hip))[3] * 3 : 0) })).sort((a, b) => a.depth - b.depth);
  const waist = (y: number, k: number) => ellipse(0, 0, 1, 1, 24).map(([a, b]) => at(below(plus([a * (legs.right.hip[0] + legs.width[0] * 0.94) * k, steps ? y * grown : y, b * 26], steps?.hips ?? [0, 0, 0]))));
  const standing = inks([...both.map(({ one }) => leg(legs, one, light, below, steps && heading)), area(hull([...waist(-158, 1), ...waist(-138, 0.9)]), legs.color)]);

  const arms = [arm(look, -1, stance.left, light, trunk), arm(look, 1, stance.right, light, trunk)].sort((a, b) => a.shoulder - b.shoulder);
  const [far, near] = arms;
  const farBehind = far.hand < far.shoulder + 22;
  // From behind, the hands are on the other side of the trunk.
  const nearBehind = steps !== undefined && near.shoulder < 34 && near.hand < near.shoulder - 14;

  const [collar, chin] = [at(trunk([0, top + 14, 2])), at(plus(nape, [stance.shift * 0.5, -10, 0]))];
  const neck = 19 * collar.k;
  const front = body.shell(top, bottom, 6);
  const under = at(plus(nape, [stance.shift - 8 * light, 34, 26]));
  const parts: TrunkParts = {
    trunk: body,
    wide,
    light,
    base: (color) => inks([area(body.lid(top + 8, shoulders[1]), color), area(body.shell(), color)]),
    shades: (out, dark, clear) => shades(body, light, top, bottom, out, dark, clear),
  };
  const { back, front: face } = head(look.head, tones, stance.expression, light, headBone, stance.look * RAD);
  return inks([
    standing,
    ...(rear ? [] : look.behind?.(trunk) ?? []),
    ...(farBehind ? [far.ink] : []),
    ...(nearBehind ? [near.ink] : []),
    tube(light, collar, chin, neck * 1.12, neck, tones.shade),
    ...look.clothes(parts),
    ...(rear ? [...(look.back?.({ trunk: behindOf(rings, trunk, turn), wide: behindOf(wideRings, trunk, turn), light }) ?? []), ...(look.behind?.(trunk) ?? [])] : []),
    inside(front, (c) => { c.save(); c.translate(under.x, under.y); c.scale(44, 20); round({ x: 0, y: 0 }, 1, '#000000', 0.3)(c); c.restore(); }),
    ...(farBehind ? [] : [thrown(far.ink, front, light, sheet), far.ink]),
    back,
    face,
    ...(nearBehind ? [] : [thrown(near.ink, front, light, sheet), near.ink]),
  ]);
}
