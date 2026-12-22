/** A main character at a moment, cut out on its own canvas, with its rim of light and its shadow. */
import type { Ctx } from '../client/cast/canvas.ts';
import { laidFrame, paintLaid, sheets, silhouette, type Laid } from '../client/cutout.ts';
import type { Pt } from '../../diagram/path.ts';
import { atomx } from './cast/atomx.ts';
import { irisac } from './cast/irisac.ts';
import { lotusCrew } from './cast/lotus-crew.ts';
import { lotusMason } from './cast/lotus-mason.ts';
import { lotus } from './cast/lotus.ts';
import { pixel } from './cast/pixel.ts';
import { shivaChemist } from './cast/shiva-chemist.ts';
import { shiva } from './cast/shiva.ts';
import { figure, trunkBone } from './figure.ts';
import type { Light } from './ink.ts';
import type { MemberLook } from './look.ts';
import type { MemberName } from './manifest.ts';
import { stanceOf, type TeamMoment } from './pose.ts';
import { lens } from './space.ts';

export const TEAM: Record<MemberName, MemberLook> = { lotus, pixel, atomx, shiva, irisac, 'lotus-crew': lotusCrew, 'shiva-chemist': shivaChemist, 'lotus-mason': lotusMason };

/** Room around the feet that a figure may use, units: arms and tool to the sides, above the head and below the floor. */
const ROOM = { side: 270, up: 530, down: 40 } as const;
export const TALLEST = Math.max(...Object.values(TEAM).map(({ tall }) => tall));
/** px of the frame per unit, for a place of this height and, if the scene asks, with this room up to the head. */
export const scaleOf = (who: MemberName, height: number, room = Number.POSITIVE_INFINITY) => Math.min(height / TALLEST, room / TEAM[who].tall);

export interface TeamPlace {
  /** Point of the floor between the feet, px of the frame. */
  x: number;
  y: number;
  /** px of the frame per unit of the drawing. */
  scale: number;
  light: Light;
  rim?: string | undefined;
}

export const inDrawing = ({ x, y, scale }: TeamPlace, point: Pt): Pt => ({ x: (point.x - x) / scale, y: (point.y - y) / scale });

/** Where the hands of a figure are on the frame, to keep them off the caption. */
export function handsOnFrame(who: MemberName, moment: TeamMoment, { x, y, scale }: TeamPlace): Pt[] {
  const stance = stanceOf(TEAM[who], moment);
  const bone = trunkBone(TEAM[who], stance);
  return [stance.left, stance.right].map(({ hand }) => {
    const [a, b] = lens(bone(hand));
    return { x: x + a * scale, y: y + b * scale };
  });
}

/** Where the canvas goes: whole pixels, so the page never resamples it. */
export function frameOf({ x, y, scale }: TeamPlace) {
  return { left: Math.floor(x - ROOM.side * scale), top: Math.floor(y - ROOM.up * scale), width: Math.ceil(ROOM.side * 2 * scale) + 1, height: Math.ceil((ROOM.up + ROOM.down) * scale) + 1 };
}

/** Box of the figure laid on the floor. */
export const shadowFrame = (place: TeamPlace, laid: Laid) => laidFrame(frameOf(place), place, laid);

const { sheet, kept } = sheets();

let drawn = '';
/** The figure alone. The shadow and the figure of one frame are the same drawing, made once. */
function drawFigure(who: MemberName, moment: TeamMoment, place: TeamPlace): Ctx {
  const { x, y, scale, light } = place;
  const key = JSON.stringify([who, moment, x, y, scale, light]);
  if (drawn === key) return kept('figure');
  const { left, top, width, height } = frameOf(place);
  const c = sheet('figure', width, height);
  c.setTransform(scale, 0, 0, scale, x - left, y - top);
  figure(TEAM[who], stanceOf(TEAM[who], moment), light, sheet)(c);
  drawn = key;
  return c;
}

const flat = (figureSheet: Ctx, color: string) => silhouette(sheet('flat', figureSheet.canvas.width, figureSheet.canvas.height), figureSheet, color);

export function paintShadow(target: Ctx, who: MemberName, moment: TeamMoment, place: TeamPlace, laid: Laid & { color: string }) {
  paintLaid(target, flat(drawFigure(who, moment, place), laid.color), frameOf(place), place, laid);
}

/** The rim is the figure once more behind itself, moved to the light and up. */
const RIM = { x: 3, y: -2 } as const;
export function paint(target: Ctx, who: MemberName, moment: TeamMoment, place: TeamPlace) {
  const { width, height } = frameOf(place);
  const c = drawFigure(who, moment, place);
  target.setTransform(1, 0, 0, 1, 0, 0);
  target.clearRect(0, 0, width, height);
  if (place.rim) target.drawImage(flat(c, place.rim).canvas, RIM.x * place.light * place.scale, RIM.y * place.scale);
  target.drawImage(c.canvas, 0, 0);
}
