/**
 * A link: the value follows a source, through a range of it (docs/index.html#animacao-vinculo). C# twin: `MotionLink`.
 *
 * `{ "link": "scene.progress", "from": [0, 1], "to": [0, 880], "offsetFrames": 0, "curve": "linear" }`. The source is the time
 * of the layer, of the scene or of the video, from 0 on its first frame to 1 on its last one; or, in another layer of the
 * scene, the value of a property (`other.value`, with `of` and `prop`) or where a point of it is on the screen (`other.x` and
 * `other.y`, with `of` and `at`). Outside `from` the ends of `to` are held, so `to` and the curve alone say how far the
 * value goes. One source, no condition and no formula.
 */
import { parseCurve, type MotionCurve } from './curve.ts';
import { has, isNotFinite, reportNotFinite, type Fields, type Report } from './fields.ts';

export const CLOCKS = ['layer.progress', 'scene.progress', 'video.progress'] as const;
export type Clock = (typeof CLOCKS)[number];
export const OTHERS = ['other.value', 'other.x', 'other.y'] as const;
export const LINK_KEYS = ['of', 'prop', 'at', 'from', 'to', 'offsetFrames', 'curve'] as const;
/** The longest video: a source farther than this is never on screen with its link. */
const MAX_OFFSET = 36_000;
const MAX_VALUE = 1_000_000;

export type OtherSource =
  | { kind: 'other.value'; of: string; prop: string }
  | { kind: 'other.x' | 'other.y'; of: string; at: readonly [number, number] };

export interface TrackLink {
  source: { kind: Clock } | OtherSource;
  from: readonly [number, number];
  to: readonly [number, number];
  offset: number;
  curve: MotionCurve;
}

/** What a link reads, for whoever wants its values. A validator gives `{}`: the shape is all it checks. */
export interface LinkTiming {
  /** The clock in frames of the owner of the value: the frame of its start and how many it has. */
  clock?(clock: Clock): { start: number; frames: number };
  /** The number of another layer at a frame of the owner, and which way it is going (elements/shared/walk.ts). */
  other?(source: OtherSource): { at(frame: number): number; way(frame: number): 1 | -1 };
}

const isOne = (list: readonly string[], value: unknown) => typeof value === 'string' && list.includes(value);

/** undefined after reporting. */
export function readLink(input: Fields, report: Report): TrackLink | undefined {
  const { link, of, prop } = input;
  if (!isOne([...CLOCKS, ...OTHERS], link)) {
    report('track.link', '/link', `link é a fonte do valor: ${[...CLOCKS, ...OTHERS].join(', ')}.`);
    return undefined;
  }
  let good = true;
  const wrong = (key: string, message: string) => {
    good = false;
    report('track.link', `/${key}`, message);
  };
  const clock = isOne(CLOCKS, link);
  const place = link === 'other.x' || link === 'other.y';
  const needs = { of: !clock, prop: link === 'other.value', at: place };
  for (const [key, needed] of Object.entries(needs)) if (!needed && has(input, key)) wrong(key, `${key} não existe em ${String(link)}.`);
  if (needs.of && typeof of !== 'string') wrong('of', 'of é o id de outra camada da mesma cena.');
  if (needs.prop && typeof prop !== 'string') wrong('prop', 'prop é o nome de um valor animado da outra camada, como "rotation".');

  /** Two numbers; undefined after reporting. */
  const pair = (key: string, message: string, fallback?: readonly [number, number]): readonly [number, number] | undefined => {
    if (!has(input, key) && fallback) return fallback;
    const value = input[key];
    if (!Array.isArray(value) || value.length !== 2) return void wrong(key, message);
    let finite = true;
    for (const [i, number] of value.entries()) {
      if (isNotFinite(number)) {
        good = finite = false;
        reportNotFinite(`/${key}/${i}`, report);
      } else if (typeof number !== 'number' || number < -MAX_VALUE || number > MAX_VALUE) return void wrong(key, message);
    }
    return finite ? (value as [number, number]) : undefined;
  };
  const at = place ? pair('at', 'at é o ponto da outra camada, em pixels da tela, onde ela o desenha sozinha: [x, y].') : undefined;
  const from = pair('from', 'from é o trecho da fonte que conta: [começo, fim].', clock ? [0, 1] : undefined);
  if (from && from[0] >= from[1]) wrong('from', 'O fim de from é maior que o começo. Num trecho sem largura o valor não teria por onde andar; para inverter, troque a ordem em to.');
  else if (from && clock && (from[0] < 0 || from[1] > 1)) wrong('from', 'O andamento vai de 0 a 1.');
  const to = pair('to', 'to são os valores no começo e no fim de from: [começo, fim].', clock ? [0, 1] : undefined);

  const offset = has(input, 'offsetFrames') ? input.offsetFrames : 0;
  if (isNotFinite(offset)) {
    good = false;
    reportNotFinite('/offsetFrames', report);
  } else if (!Number.isInteger(offset) || Math.abs(offset as number) > MAX_OFFSET) wrong('offsetFrames', `offsetFrames é o atraso em quadros, um número inteiro de -${MAX_OFFSET} a ${MAX_OFFSET}; negativo adianta.`);

  const written = has(input, 'curve') ? input.curve : 'linear';
  let curve: MotionCurve | undefined;
  if (typeof written !== 'string') report('track.type', '/curve', 'A curva é um texto, como "ease-out" ou "speed(0.2,0.4)".');
  else {
    const parsed = parseCurve(written);
    if (!parsed.ok) report(parsed.error.code, '/curve', parsed.error.message);
    else if (['hold', 'elastic', 'bounce'].includes(parsed.curve.kind)) wrong('curve', `${parsed.curve.text} se conta em quadros, e um vínculo se conta pela fonte. Use outra curva, ou points.`);
    else curve = parsed.curve;
  }
  if (!good || !curve || !from || !to) return undefined;
  const source = clock ? { kind: link as Clock } : place ? { kind: link as 'other.x', of: of as string, at: at! } : { kind: 'other.value' as const, of: of as string, prop: prop as string };
  return { source, from, to, offset: offset as number, curve };
}

/**
 * The frame of the owner, whole or not, in which a clock shows `share`: 1 is its last frame, not the one after it. A clock
 * of a single frame shows 1.
 */
export function clockFrame({ start, frames }: { start: number; frames: number }, share: number): number {
  return start + (frames - 1) - (1 - share) * Math.max(1, frames - 1);
}
