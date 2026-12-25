// How a layer moves, as pictures: where each value is over time (Value Graph) and how fast it changes (Speed Graph).
// Read on a phone by someone who does not know the words «curve» or «easing», so it says in plain sentences what each
// stretch does. Pure: the browser only takes the screenshot (scripts/curves.ts).
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { holdersOf } from '../../src/lint/holders.ts';
import { scenePlace, timingIn } from '../../src/elements/shared/scene-tracks.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { nodeShare, resolvePath } from '../../src/time/path.ts';
import { resolveTrack, trackAt, trackExtent, trackTurns, type Track, type TrackPoint } from '../../src/time/track.ts';
import { repeatAt } from '../../src/time/repeat.ts';
import { ExampleError } from './example-error.ts';

export interface LayerGraph {
  heading: string;
  /** Absolute frame where the frames of the graph start to count. */
  start: number;
  durationFrames: number;
  /** Document says `word`, the picture says which one. By prop and point. */
  words: ReadonlyMap<string, string>;
  tracks: { prop: string; track: Track }[];
}

interface Look {
  title: string;
  /** Of the number shown; the speed adds « por segundo». */
  unit: string;
  factor: number;
  /** The number grows downwards on the screen, so the picture does too. */
  down?: boolean;
}

/** The props of motion.move by everyday names. Any other prop goes by its label in the manifest, in its own number. */
const LOOKS: Record<string, Look> = {
  x: { title: 'Lugar, para os lados', unit: ' px', factor: 1 },
  y: { title: 'Lugar, para cima e para baixo', unit: ' px', factor: 1, down: true },
  scale: { title: 'Tamanho', unit: '%', factor: 100 },
  rotation: { title: 'Giro', unit: '°', factor: 1 },
  opacity: { title: 'Quanto aparece', unit: '%', factor: 100 },
};

const number = (value: number, decimals: number) => (Math.abs(value) < 0.5 / 10 ** decimals ? 0 : value).toFixed(decimals).replace(/\.0+$/, '').replace('.', ',').replace('-', '−');
const shown = (value: number, { factor, unit }: Look) => `${number(value * factor, Math.abs(value * factor) < 10 ? 1 : 0)}${unit}`;
const seconds = (frames: number, fps: number) => `${number(frames / fps, 2)} s`;

/**
 * The layer asked for: its id, or `cena/camada` counted from 0, as `npm run moments` prints. A layer that a
 * motion.move draws answers with the movement of its host, because it is the drawn layer people know.
 */
export function layerGraph(composition: ResolvedComposition, manifest: AnimationManifest, asked: string): LayerGraph {
  const [, reference, name] = /^([^=]+)(?:=(.*))?$/s.exec(asked) ?? [];
  const all = composition.scenes.flatMap((scene, s) => (scene.kind === 'layers' ? scene.layers.map((layer, l) => ({ scene, layer, place: `${s}/${l}` })) : []));
  const found = all.find(({ layer, place }) => place === reference || layer.id.toLowerCase() === reference?.toLowerCase());
  if (!found) throw new ExampleError(`não achei a camada "${asked}". Use o id dela, ou cena/camada contando do 0: ${all.map(({ place, layer }) => `${place} (${layer.element.id})`).join(', ')}`);
  const isMove = (layer: { element: { id: string } }) => layer.element.id === 'motion.move';
  const host = isMove(found.layer) || found.scene.kind !== 'layers' ? undefined : holdersOf(found.scene, found.layer).find(isMove);
  const layer = host ?? found.layer;
  // A group of several layers has no name of its own to show.
  const drawn = isMove(layer) ? all.find((item) => String(layer.props.content).toLowerCase() === item.layer.id.toLowerCase())?.layer ?? layer : layer;

  const entryOf = (ref: { id: string; version: number }) => manifest.elements.find((entry) => entry.id === ref.id && entry.version === ref.version)!;
  const start = found.scene.startFrame + layer.startFrame;
  const durationFrames = layer.endFrame - layer.startFrame;
  const place = scenePlace(composition, found.scene);
  const words = new Map<string, string>();
  const tracks: LayerGraph['tracks'] = [];
  for (const [prop, schema] of Object.entries(entryOf(layer.element).props)) {
    if (schema.type !== 'track' || layer.props[prop] === undefined) continue;
    // A point by node is of the path the value walks.
    const { path } = schema.along ? resolvePath(layer.props[schema.along]) : { path: null };
    const { track } = resolveTrack(layer.props[prop], { ...timingIn(place, layer, prop), nodeAt: path ? (id) => nodeShare(path, id) : undefined });
    if (!track || trackExtent(track).min === trackExtent(track).max) continue;
    tracks.push({ prop, track });
    (layer.props[prop] as { points?: { word?: number }[] }).points?.forEach(({ word }, i) => {
      if (word !== undefined) words.set(`${prop}/${i}`, composition.words!.find((item) => item.index === word)!.text.replace(/[.,;:!?…]+$/u, ''));
    });
  }
  if (tracks.length === 0) throw new ExampleError(`a camada "${asked}" não tem valor que mude no tempo.`);
  const { text } = drawn.props;
  return { heading: name || (typeof text === 'string' ? `«${text}»` : entryOf(drawn.element).name), start, durationFrames, words, tracks };
}

/** What a stretch between two points does, for someone who will only watch the video. */
export function describeStretch(from: TrackPoint, to: TrackPoint, fps: number, look: Look): string {
  const frames = to.frame - from.frame;
  if (to.value === from.value) return `Fica parado em ${shown(from.value, look)}.`;
  const { curve } = from;
  const way = `Vai de ${shown(from.value, look)} a ${shown(to.value, look)} em ${seconds(frames, fps)}`;
  const at = (share: number) => seconds(share * frames, fps);
  if (curve.kind === 'hold') return `Fica em ${shown(from.value, look)} e salta para ${shown(to.value, look)}, sem caminho no meio.`;
  if (curve.kind === 'linear') return `${way}, sempre na mesma velocidade: arranca e para de uma vez.`;
  if (curve.kind === 'ease-in') return `${way}: começa devagar e termina na maior velocidade.`;
  if (curve.kind === 'ease-out') return `${way}: começa na maior velocidade e freia até parar.`;
  if (curve.kind === 'ease-in-out') return `${way}: acelera até a metade e freia até parar.`;
  if (curve.kind === 'speed') {
    const [up, down] = curve.ramps!;
    const steps = [up > 0 ? `acelera durante ${at(up)}` : 'já começa na maior velocidade', down > 0 ? `freia nos últimos ${at(down)}` : 'termina na maior velocidade'];
    return `${way}: ${steps.join(' e ')}.`;
  }
  const turns = trackTurns({ kind: 'points', points: [from, to] });
  if (curve.kind === 'elastic') return `${way}: chega depressa${turns.length > 0 ? `, passa do ponto e volta (${turns.map((turn) => shown(turn.value, look)).join(', ')})` : ''} e assenta.`;
  if (curve.kind === 'bounce') {
    const hops = turns.filter((_, i) => i % 2 === 1);
    return `${way}: cai cada vez mais depressa e bate no fim aos ${at(curve.stretches![0])}${hops.length > 0 ? `; pula ${hops.length === 1 ? 'uma vez' : `${hops.length} vezes, cada uma menor`} (até ${hops.map((turn) => shown(turn.value, look)).join(' e ')})` : ''}.`;
  }
  return `${way}, com uma curva própria${turns.length > 0 ? `: passa até ${turns.map((turn) => shown(turn.value, look)).join(' e ')} e volta` : ''}.`;
}

/** What the repetition and the wobble of a value do, in the same words. */
export function describeModifiers(track: Track, fps: number, look: Look): string[] {
  const told: string[] = [];
  if (track.kind === 'link') told.push('Acompanha outra camada, quadro a quadro.');
  if (track.kind === 'points' && track.linked) told.push(`Acompanha o tempo, de ${shown(track.points[0].value, look)} a ${shown(track.points[1].value, look)}.`);
  if (track.kind === 'points' && track.repeat) {
    const { mode, finish, passes, pause, unit, length } = track.repeat;
    const ways = { restart: 'Recomeça do início', 'ping-pong': 'Vai e volta', add: 'Repete, cada vez a partir de onde parou' }[mode];
    const end = finish ? { cut: 'até a camada acabar', lap: 'e para no fim da última volta que cabe', brake: 'e freia até parar no fim', fit: 'com as voltas ajustadas para acabar no último quadro' }[finish] : `${passes} ${passes === 1 ? 'vez' : 'vezes'}${mode === 'ping-pong' ? ', contando a ida e a volta' : ''}`;
    told.push(`${ways} ${end}. Cada passada dura ${seconds(length / unit, fps)}${pause > 0 ? `, com ${seconds(pause / unit, fps)} parado entre elas` : ''}.`);
  }
  if (track.wobble) {
    const { amount, hz, smooth } = track.wobble;
    told.push(`Treme até ${shown(amount, look)} para cada lado, umas ${number(hz, 1)} vezes por segundo, ${smooth >= 0.5 ? 'macio' : 'seco'}. É um sorteio que se repete igual em todo vídeo.`);
  }
  return told;
}

/** Repeated, wobbling or linked: drawn frame by frame, because it is no longer the way from one point to the next. */
const isLive = (track: Track) => track.wobble !== undefined || track.kind === 'link' || (track.kind === 'points' && (track.repeat !== undefined || track.linked === true));
/** Between which values the drawing goes. What a link may reach is written with room to spare: only what it does counts. */
function drawnExtent(track: Track, durationFrames: number): { min: number; max: number } {
  if (track.kind !== 'link') return trackExtent(track);
  const values = Array.from({ length: durationFrames }, (_, frame) => trackAt(track, frame));
  return { min: Math.min(...values), max: Math.max(...values) };
}
/** The points someone wrote: a link has none. */
const dotsOf = (track: Track) => (track.kind === 'points' && !track.linked ? track.points : []);

/** Units per second at a frame, taken from the frames beside it. The jump of a new pass is a jump, not speed. */
function liveSpeed(track: Track, frame: number, fps: number): number {
  const passAt = (at: number) => (track.kind === 'points' && track.repeat?.mode === 'restart' && at > track.points[0].frame ? repeatAt(track.repeat, at - track.points[0].frame).pass : 0);
  const [a, b] = [Math.max(0, frame - 0.05), frame + 0.05];
  return passAt(a) === passAt(b) ? (Math.abs(trackAt(track, b) - trackAt(track, a)) / (b - a)) * fps : 0;
}

/** Units per second at a frame of a stretch, never negative. A jump has no speed: it is drawn as a jump. */
export function speedAt(from: TrackPoint, to: TrackPoint, frame: number, fps: number): number {
  if (from.curve.kind === 'hold') return 0;
  const a = Math.max(from.frame, frame - 0.05);
  const b = Math.min(to.frame, frame + 0.05);
  const track: Track = { kind: 'points', points: [from, to] };
  return (Math.abs(trackAt(track, b) - trackAt(track, a)) / (b - a)) * fps;
}

const WIDTH = 1080;
const LEFT = 60;
const RIGHT = 60;
const PLOT = WIDTH - 2 * 24 - LEFT - RIGHT;
const VALUE = { top: 70, height: 300 };
const SPEED = { top: 500, height: 220 };
/** A label on the time line needs this much room. */
const LABEL_ROOM = 145;
const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;');

interface Shared {
  fps: number;
  /** Same scale in every layer of the picture: a flat line must not look as fast as a peak. */
  value: { min: number; max: number };
  speed: number;
  from: number;
  to: number;
}

function graphSvg({ track, prop }: LayerGraph['tracks'][number], graph: LayerGraph, look: Look, { fps, value, speed, from, to }: Shared): string {
  const points = dotsOf(track);
  const x = (frame: number) => LEFT + ((frame - from) / (to - from)) * PLOT;
  const y = (v: number) => {
    const share = (v - value.min) / (value.max - value.min);
    return VALUE.top + VALUE.height * (look.down ? share : 1 - share);
  };
  const z = (v: number) => SPEED.top + SPEED.height * (1 - v / speed);
  const line = (list: [number, number][]) => list.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(' ');
  const where: [number, number][] = isLive(track) ? [] : [[x(from), y(points[0].value)]];
  const fast: [number, number][] = [[x(from), z(0)]];
  for (let n = 0; isLive(track) && n <= (to - from) * 4; n++) {
    where.push([x(from + n / 4), y(trackAt(track, from + n / 4))]);
    fast.push([x(from + n / 4), z(liveSpeed(track, from + n / 4, fps))]);
  }
  (isLive(track) ? [] : points.slice(0, -1)).forEach((a, i) => {
    const b = points[i + 1];
    const steps = Math.max(24, (b.frame - a.frame) * 4);
    const jumps = a.curve.kind === 'hold';
    fast.push([x(a.frame), z(0)]);
    for (let n = 0; n <= steps; n++) {
      const frame = a.frame + ((b.frame - a.frame) * n) / steps;
      where.push([x(frame), y(jumps ? a.value : trackAt({ kind: 'points', points: [a, b] }, frame))]);
      fast.push([x(frame), z(speedAt(a, b, frame, fps))]);
    }
    fast.push([x(b.frame), z(0)]);
  });
  const last = points[points.length - 1];
  if (!isLive(track)) where.push([x(last.frame), y(last.value)], [x(to), y(last.value)]);
  fast.push([x(to), z(0)]);

  // The ends are always named; a point too close to a named one keeps only its dot.
  const named: number[] = [];
  for (const { frame } of points.length > 0 ? [points[0], last, ...points.slice(1, -1)] : []) if (named.every((other) => Math.abs(x(other) - x(frame)) >= LABEL_ROOM)) named.push(frame);
  const marks = points.map((point, i) => {
    const at = x(point.frame);
    const word = graph.words.get(`${prop}/${i}`);
    // One near the left edge starts at its line, so that it does not run into the first.
    const anchor = at < LEFT + 180 ? 'start' : at > LEFT + PLOT - 80 ? 'end' : 'middle';
    const above = y(point.value) > VALUE.top + 45;
    const label = !named.includes(point.frame) ? '' : `<text x="${at.toFixed(1)}" y="782" text-anchor="${anchor}">${seconds(point.frame, fps)}</text><text class="small" x="${at.toFixed(1)}" y="822" text-anchor="${anchor}">quadro ${point.frame}</text>${word === undefined ? '' : `<text class="small word" x="${at.toFixed(1)}" y="860" text-anchor="${anchor}">«${escape(word)}»</text>`}`;
    const value = label && `<text x="${at.toFixed(1)}" y="${(y(point.value) + (above ? -22 : 48)).toFixed(1)}" text-anchor="${anchor}">${shown(point.value, look)}</text>`;
    return `<path class="when" d="M${at.toFixed(1)} ${VALUE.top}V${SPEED.top + SPEED.height}"/><circle cx="${at.toFixed(1)}" cy="${y(point.value).toFixed(1)}" r="11"/>${value}${label}`;
  }).join('');
  const base = `<path class="axis" d="M${LEFT} ${SPEED.top + SPEED.height}H${LEFT + PLOT}M${LEFT} ${VALUE.top + VALUE.height}H${LEFT + PLOT}"/>`;
  return `<svg width="${WIDTH - 48}" height="${graph.words.size > 0 ? 880 : 840}">${base}` +
    `<polygon class="fast" points="${line(fast)}"/><polyline class="fast-line" points="${line(fast)}"/>` +
    `<polyline class="where" points="${line(where)}"/>${marks}` +
    `<text class="name" x="${LEFT}" y="36">Caminho</text><text class="name" x="${LEFT}" y="${SPEED.top - 58}">Velocidade</text><text class="small" x="${LEFT}" y="${SPEED.top - 20}">no máximo ${shown(topSpeed(track, graph.durationFrames, fps), look)} por segundo</text></svg>`;
}

/** Speed at the fastest place of a value. */
function topSpeed(track: Track, durationFrames: number, fps: number): number {
  if (isLive(track)) return Math.max(...Array.from({ length: (durationFrames - 1) * 4 }, (_, n) => liveSpeed(track, n / 4, fps)));
  const points = dotsOf(track);
  return Math.max(...points.slice(0, -1).flatMap((a, i) => {
    const b = points[i + 1];
    return Array.from({ length: 101 }, (_, n) => speedAt(a, b, a.frame + ((b.frame - a.frame) * n) / 100, fps));
  }));
}

/** Stretches told in words; the rest is in the picture. */
const MAX_SENTENCES = 6;

/** The whole page: one card per value, layer after layer. */
export function graphHtml(graphs: readonly LayerGraph[], manifest: AnimationManifest, fps: number): string {
  const lookOf = (prop: string): Look => LOOKS[prop] ?? { title: manifest.elements.map((entry) => entry.props[prop]).find((schema) => schema?.type === 'track')?.label ?? prop, unit: '', factor: 1 };
  const everyTrack = graphs.flatMap((graph) => graph.tracks.map((item) => ({ ...item, durationFrames: graph.durationFrames })));
  // What repeats or wobbles is worth seeing whole.
  const frames = everyTrack.flatMap(({ track, durationFrames }) => (isLive(track) || track.kind === 'fixed' ? [0, durationFrames - 1] : track.points.map((point) => point.frame)));
  const shortest = Math.min(...graphs.map((graph) => graph.durationFrames)) - 1;
  // A little of the stillness on each side, and nothing of the rest of a long layer.
  const from = Math.max(0, Math.min(...frames) - 6);
  const to = Math.max(Math.min(Math.max(...frames) + 6, shortest), Math.max(...frames), from + 1);
  const sections = graphs.map((graph) => {
    const cards = graph.tracks.map((item) => {
      const look = lookOf(item.prop);
      const same = everyTrack.filter(({ prop }) => prop === item.prop);
      const extents = same.map(({ track, durationFrames }) => drawnExtent(track, durationFrames));
      const shared: Shared = {
        fps, from, to, speed: Math.max(...same.map(({ track, durationFrames }) => topSpeed(track, durationFrames, fps))) || 1,
        value: { min: Math.min(...extents.map(({ min }) => min)), max: Math.max(...extents.map(({ max }) => max)) },
      };
      const points = dotsOf(item.track);
      const told = [...describeModifiers(item.track, fps, look), ...points.slice(0, -1).map((point, i) => describeStretch(point, points[i + 1], fps, look))];
      const list = told.slice(0, MAX_SENTENCES).map((sentence) => `<li>${escape(sentence)}</li>`).join('') + (told.length > MAX_SENTENCES ? `<li>E mais ${told.length - MAX_SENTENCES} trechos, no desenho.</li>` : '');
      return `<article><h2>${escape(look.title)}</h2>${graphSvg(item, graph, look, shared)}<ul>${list}</ul></article>`;
    }).join('');
    const when = graph.start === 0 ? 'O tempo conta do começo do vídeo.' : `O tempo conta do começo da camada, que entra aos ${seconds(graph.start, fps)} do vídeo.`;
    return `<section><h1>${escape(graph.heading)}</h1><p>${when}</p>${cards}</section>`;
  }).join('');
  return `<!doctype html><meta charset="utf-8"><style>
body{margin:0;padding:24px;box-sizing:border-box;width:${WIDTH}px;background:#fff;color:#111;font:400 34px/1.35 "Segoe UI",Arial,sans-serif}
h1{margin:0;font-size:52px}h2{margin:0 0 20px;font-size:42px}p{margin:4px 0 24px;color:#444}section+section{margin-top:40px;border-top:6px solid #111;padding-top:28px}
article{margin-bottom:36px}ul{margin:8px 0 0;padding-left:44px}svg{display:block}text{font:600 34px "Segoe UI",Arial,sans-serif;fill:#111;stroke:#fff;stroke-width:10;paint-order:stroke;stroke-linejoin:round}
.small{font-size:30px;font-weight:400;fill:#444}.word{font-weight:600;fill:#111}.name{font-size:36px;font-weight:700}.where{fill:none;stroke:#0b62c4;stroke-width:8;stroke-linejoin:round}circle{fill:#0b62c4;stroke:#fff;stroke-width:4}
.fast{fill:#f3c9a4}.fast-line{fill:none;stroke:#b64a00;stroke-width:6;stroke-linejoin:round}.axis{stroke:#888;stroke-width:3;fill:none}.when{stroke:#aaa;stroke-width:3;stroke-dasharray:6 9;fill:none}
</style>${sections}`;
}
