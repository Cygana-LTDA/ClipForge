/** The figure of a client at a moment, cut out on its own canvas (docs/planos/identidade-animacao-lotus.md, «Lugar do personagem»). */
import { clamp, lerp, type Ctx } from './cast/canvas.ts';
import type { Look, Pose } from './cast/look.ts';
import { pixelPerson } from './cast/pixel-person.ts';
import type { Pt } from '../../diagram/path.ts';
import { laidFrame, paintLaid, sheets, silhouette, type Laid } from './cutout.ts';
import type { ClientName } from './manifest.ts';
import type { ClientMood, MoodChange } from './timeline.ts';

/** `size`: how much of its place it takes. `tall`: from the feet to the top of the head, units of its drawing, measured on its tallest state. */
export const CAST: Record<ClientName, { look: Look<any>; size: number; tall: number }> = {
  'pixel-person': { look: pixelPerson, size: 0.98, tall: 303 },
};

/** Units of the drawing: the floor, the middle of the body and the part of the stage a figure may use. */
export const STAGE = { floor: 440, middle: 125, width: 300, height: 470, tallest: 430 } as const;
/** px of the frame per unit of the drawing, for a place of this height and, if the scene asks, with this room up to the head. */
export function scaleOf(who: ClientName, height: number, room = Number.POSITIVE_INFINITY): number {
  const { size, tall } = CAST[who];
  return Math.min((height / STAGE.tallest) * size, room / tall);
}
/** Room around the drawing for the rim and the cutout. */
const MARGIN = 14;
/** The rim is the figure once more behind itself, moved to the light (left and up, as in the scenes in perspective). */
const RIM = [-3, -2] as const;

export interface Moment {
  moods: readonly MoodChange[];
  /** Frame of the layer. */
  frame: number;
  fps: number;
  mouth: number;
  beat: number;
  /** Where the front hand goes, in units of the drawing, and how much of the way it has gone. */
  reach?: Pt & { amount: number };
}

/** The pose at a moment (pure). */
export function poseOf(look: Look<any>, { moods, frame, fps, mouth, beat, reach }: Moment): Pose<any> {
  let t = Math.max(0, frame / fps);
  if (look.fps) t = Math.floor(t * look.fps + 1e-6) / look.fps;
  // The same tolerance both ways: a state that begins on this frame has begun.
  const now = t * fps + 1e-3;
  let i = moods.length - 1;
  while (i > 0 && now < moods[i].at) i--;
  const { mood, at } = moods[i];
  const before: ClientMood = moods[Math.max(0, i - 1)].mood;
  // The first state has always been there: frame 0 already reads.
  const local = i === 0 ? 1 + t : t - at / fps;
  const k = i === 0 ? 1 : clamp(local / look.seconds);
  const way = look.ease(k);
  const [a, b] = [look.poses[before], look.poses[mood]];
  const numbers = Object.fromEntries(Object.keys(b).map((key) => [key, lerp(a[key], b[key], way)]));
  if (mood === 'talking' && 'my' in numbers) numbers.my -= beat * (HAND_BEAT / (look.cell ?? 1));
  if (reach && look.arm) {
    // A point too far for the arm is shown, not touched: the hand stops on the way to it.
    const { x, y, length } = look.arm;
    const cell = look.cell ?? 1;
    const [dx, dy] = [reach.x / cell - x, reach.y / cell - y];
    const far = Math.min(1, length / Math.max(1, Math.hypot(dx, dy)));
    numbers.mx = lerp(numbers.mx, x + dx * far, reach.amount);
    numbers.my = lerp(numbers.my, y + dy * far, reach.amount);
  }
  return { ...numbers, face: way >= 0.35 ? mood : before, t, mouth: mood === 'talking' ? mouth : 0 } as Pose<any>;
}
/** How far the hand goes up at the start of a word, units. */
const HAND_BEAT = 9;

const { sheet, kept } = sheets();

export interface Place {
  /** Point of the floor under the middle of the figure, px of the frame. */
  x: number;
  y: number;
  /** px of the frame per unit of the drawing. */
  scale: number;
  left: boolean;
  rim?: string | undefined;
}

/** A point of the frame in the units of the drawing. */
export const inDrawing = ({ x, y, scale, left }: Place, point: Pt): Pt => ({ x: STAGE.middle + ((point.x - x) / scale) * (left ? -1 : 1), y: STAGE.floor + (point.y - y) / scale });

/** Where the front hand of a figure is on the frame, to keep it off the caption. */
export function handOnFrame(who: ClientName, moment: Moment, { x, y, scale, left }: Place): Pt {
  const { look } = CAST[who];
  const { mx, my } = poseOf(look, moment);
  const cell = look.cell ?? 1;
  return { x: x + (mx * cell - STAGE.middle) * scale * (left ? -1 : 1), y: y + (my * cell - STAGE.floor) * scale };
}

/** Where the canvas goes: whole pixels, so the page never resamples it. */
export function frameOf({ x, y, scale, left }: Place) {
  const before = (left ? STAGE.width - STAGE.middle : STAGE.middle) + MARGIN;
  const [x0, y0] = [Math.floor(x - before * scale), Math.floor(y - (STAGE.floor + MARGIN) * scale)];
  return { left: x0, top: y0, width: Math.ceil((STAGE.width + MARGIN * 2) * scale) + 1, height: Math.ceil((STAGE.height + MARGIN) * scale) + 1 };
}

/** Box of the shadow on the frame: the figure laid on the floor. */
export const shadowFrame = (place: Place, laid: Laid) => laidFrame(frameOf(place), place, laid);

let drawn: { who: ClientName; key: string } | undefined;
/** The figure alone. The shadow and the figure of one frame are the same drawing, made once. */
function drawFigure(who: ClientName, moment: Moment, place: Place): Ctx {
  const { look } = CAST[who];
  const { x, y, scale, left } = place;
  const box = frameOf(place);
  const key = JSON.stringify([moment, x, y, scale, left]);
  if (drawn?.who === who && drawn.key === key) return kept('figure');
  const figure = sheet('figure', box.width, box.height);
  // The stage drawing faces right; the fraction of a pixel of the place stays inside the drawing.
  figure.setTransform(left ? -scale : scale, 0, 0, scale, x - box.left + (left ? 1 : -1) * STAGE.middle * scale, y - box.top - STAGE.floor * scale);
  look.draw(figure, poseOf(look, moment));
  drawn = { who, key };
  return figure;
}

/** The silhouette in one color, laid on the floor by the light of the scene. */
export function paintShadow(target: Ctx, who: ClientName, moment: Moment, place: Place, shadow: Laid & { color: string }) {
  const box = frameOf(place);
  paintLaid(target, silhouette(sheet('flat', box.width, box.height), drawFigure(who, moment, place), shadow.color), box, place, shadow);
}

export function paint(target: Ctx, who: ClientName, moment: Moment, place: Place) {
  const { scale, rim } = place;
  const box = frameOf(place);
  const figure = drawFigure(who, moment, place);

  target.setTransform(1, 0, 0, 1, 0, 0);
  target.clearRect(0, 0, box.width, box.height);
  if (rim) target.drawImage(silhouette(sheet('behind', box.width, box.height), figure, rim, [[RIM[0] * scale, RIM[1] * scale]]).canvas, 0, 0);
  target.drawImage(figure.canvas, 0, 0);
}
