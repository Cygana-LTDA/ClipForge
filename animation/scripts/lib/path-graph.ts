// The way of what walks along a line, as one picture over a frame of the video: the line, where it is every tenth of a
// second, where it goes and when it reaches each node. Read on a phone by who will only watch the video. Pure: the
// browser only takes the screenshot (scripts/path.ts), and the places come from the functions the render uses.
import { isLayered, type ResolvedComposition } from '../../src/composition/types.ts';
import { scenePlace, timingIn } from '../../src/elements/shared/scene-tracks.ts';
import { walkerPose, walkOf, type Queue, type Walk } from '../../src/elements/shared/walk.ts';
import { layerWalk } from '../../src/lint/layer-walk.ts';
import { distance, pathAt, pathHeading, type PathPoint } from '../../src/time/path.ts';
import { ExampleError } from './example-error.ts';

export interface WalkPicture {
  heading: string;
  /** Frame of the video where the frames of the layer start to count, and the frame drawn behind. */
  start: number;
  behind: number;
  walk: Walk;
  queue: Queue;
  /** The first pass: what repeats goes the same way again. */
  from: number;
  to: number;
  repeats: boolean;
  /** Last frame of the layer. */
  last: number;
}

/** A route the map cannot draw is a problem of the document: only its message is shown. */
function walkOrRefuse(...asked: Parameters<typeof layerWalk>): ReturnType<typeof layerWalk> {
  try {
    return layerWalk(...asked);
  } catch (error) {
    throw new ExampleError((error as Error).message.replace(/^runtime\.render_failed: /, ''));
  }
}

/** The layer asked for: its id, or `cena/camada` counted from 0. One that is taken along answers with the walk it is in. */
export function walkPicture(composition: ResolvedComposition, asked: string): WalkPicture {
  const [, reference, name] = /^([^=]+)(?:=(.*))?$/s.exec(asked) ?? [];
  const all = composition.scenes.flatMap((scene, s) => (isLayered(scene) ? scene.layers.map((layer, l) => ({ scene, layer, place: `${s}/${l}` })) : []));
  const walks = all.flatMap(({ scene, layer, place }) => {
    const start = scene.startFrame + layer.startFrame;
    const found = walkOrRefuse(layer, timingIn(scenePlace(composition, scene), layer, 'progress'), composition.width > composition.height);
    return found ? [{ ...found, layer, place, start }] : [];
  });
  const wanted = all.find(({ layer, place }) => place === reference || layer.id.toLowerCase() === reference?.toLowerCase())?.layer.id.toLowerCase();
  const item = walks.find(({ layer, queue }) => layer.id.toLowerCase() === wanted || queue.layers.some(({ content }) => content.toLowerCase() === wanted));
  if (!item) throw new ExampleError(`a camada "${asked}" não anda por um caminho. As que fazem andar: ${walks.map(({ place, layer }) => `${place} (${layer.element.id})`).join(', ') || 'nenhuma'}`);
  const { progress, path, length, queue, start, layer } = item;
  if (progress.kind === 'fixed' || progress.points.length < 2) throw new ExampleError(`o andamento da camada "${asked}" não muda no tempo.`);
  const last = layer.endFrame - layer.startFrame - 1;
  // A link may move at any frame.
  const written = progress.kind === 'points' && !progress.linked ? progress.points.map(({ frame }) => frame) : [0, last];
  const from = written[0];
  const to = Math.min(last, written[written.length - 1]);
  return { heading: name || 'Trajeto', start, behind: start + Math.floor((from + to) / 2), walk: walkOf(path, progress, length), queue, from, to, repeats: progress.kind === 'points' && progress.repeat !== undefined, last };
}

/** Closer marks than this do not read as marks on a phone; a long walk gets them farther apart in time. */
const MAX_MARKS = 80;

/** Frames of the marks: every tenth of a second, or every half, whole second… when there would be too many. */
export function markFrames({ from, to }: Pick<WalkPicture, 'from' | 'to'>, fps: number): { every: number; frames: number[] } {
  const every = [0.1, 0.5, 1, 5].find((step) => (to - from) / (step * fps) <= MAX_MARKS) ?? 30;
  const frames = Array.from({ length: Math.floor((to - from) / (every * fps) + 1e-9) + 1 }, (_, n) => from + n * every * fps);
  return { every, frames: frames[frames.length - 1] < to ? [...frames, to] : frames };
}

const seconds = (frames: number, fps: number) => `${(frames / fps).toFixed(2).replace(/\.?0+$/, '').replace('.', ',')} s`;
const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const outside = ({ x, y }: PathPoint, { width, height }: { width: number; height: number }) => x < 0 || y < 0 || x > width || y > height;

/** When the first walker reaches each node, on the first pass; null when it never does. */
export function nodeTimes({ walk, from, to }: Pick<WalkPicture, 'walk' | 'from' | 'to'>): (number | null)[] {
  const places = Array.from({ length: to - from + 1 }, (_, n) => walk.lengthAt(from + n));
  return walk.path.nodes.map(({ length }) => {
    const n = places.findIndex((at, i) => Math.abs(at - length) < 0.01 || (i > 0 && (places[i - 1] - length) * (at - length) < 0));
    return n < 0 ? null : from + n;
  });
}

/** `captions`: boxes of the captions at the marks, to say when the walk goes over them. */
export function walkFacts(picture: WalkPicture, frame: { width: number; height: number }, fps: number, captions: readonly { frame: number; box: { left: number; top: number; right: number; bottom: number } }[] = []): string[] {
  const { walk, queue, from, to, start, last } = picture;
  const place = (at: number, k = 0) => walkerPose(walk, queue, k, at);
  const walked = Math.abs(walk.lengthAt(to) - walk.lengthAt(from));
  const facts = [`Anda ${Math.round(walked)} px em ${seconds(to - from, fps)}${picture.repeats ? ' e repete' : ''}.`];
  if (queue.layers.length > 1) facts.push(`São ${queue.layers.length} em fila; as marcas são da primeira.`);
  if (outside(place(from), frame)) facts.push('Começa fora da tela.');
  if (queue.layers.some((_, k) => outside(place(last, k), frame))) facts.push('Atenção: termina fora da tela.');
  const over = captions.filter(({ frame: at, box }) => queue.layers.some((_, k) => {
    const { x, y } = place(at - start, k);
    return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
  })).map(({ frame: at }) => at - start);
  if (over.length > 0) facts.push(`Atenção: passa sobre a legenda, a partir de ${seconds(over[0], fps)}.`);
  return facts;
}

const WIDTH = 1080;
const PAD = 24;

/** The whole page: one picture per walk. `image`: absolute URL of the frame behind. */
export function pathHtml(pictures: readonly (WalkPicture & { image: string; facts: readonly string[] })[], { width, height }: { width: number; height: number }, fps: number): string {
  // The numbers keep their size on the page whatever the size of the frame.
  const unit = width / (WIDTH - 2 * PAD);
  const n = (value: number) => (value * unit).toFixed(1);
  const sections = pictures.map((picture) => {
    const { walk, queue, from, to, start } = picture;
    const { path } = walk;
    const at = (frame: number) => walkerPose(walk, queue, 0, frame);
    const line = path.points.map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
    const { every, frames } = markFrames(picture, fps);
    const marks = frames.map((frame) => { const { x, y } = at(frame); return `<circle class="mark" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${n(8)}"/>`; }).join('');
    // Arrows a third and two thirds of the way, on the line and not at a frame: one that brakes would pile them up.
    const [first, end] = [walk.lengthAt(from), walk.lengthAt(to)];
    const arrows = [0.33, 0.67].map((share) => {
      const length = first + (end - first) * share;
      const { x, y } = pathHeading(path, length, 12 * unit);
      const turn = (Math.atan2(end < first ? -y : y, end < first ? -x : x) * 180) / Math.PI;
      const place = pathAt(path, length);
      return `<path class="way" transform="translate(${place.x.toFixed(1)} ${place.y.toFixed(1)}) rotate(${turn.toFixed(1)})" d="M${n(-16)} ${n(-26)}L${n(30)} 0L${n(-16)} ${n(26)}Z"/>`;
    }).join('');
    const [a, b] = [at(from), at(to)];
    const ends = `<circle class="start" cx="${a.x.toFixed(1)}" cy="${a.y.toFixed(1)}" r="${n(24)}"/><rect class="end" x="${(b.x - 22 * unit).toFixed(1)}" y="${(b.y - 22 * unit).toFixed(1)}" width="${n(44)}" height="${n(44)}"/>`;
    const taken: PathPoint[] = [];
    const label = (point: PathPoint, text: string) => {
      const x = Math.min(width - 90 * unit, Math.max(90 * unit, point.x));
      const clear = (y: number) => taken.every((other) => Math.abs(other.x - x) > 130 * unit || Math.abs(other.y - y) > 44 * unit);
      const y = [-44, 70, -92, 118].map((away) => point.y + away * unit).find((candidate) => clear(candidate) && candidate > 40 * unit && candidate < height - 10 * unit);
      if (y === undefined) return '';
      taken.push({ x, y });
      return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}">${text}</text>`;
    };
    // A node where the walk starts or ends has its time already.
    const times = nodeTimes(picture).map((frame, i) => ([a, b].some((point) => distance(point, pathAt(path, path.nodes[i].length)) < 1) ? null : frame));
    const labels = [label(a, seconds(from, fps)), label(b, seconds(to, fps)), ...times.map((frame) => (frame === null ? '' : label(at(frame), seconds(frame, fps))))].join('');
    return `<section><h1>${escape(picture.heading)}</h1><figure><img src="${escape(picture.image)}"><svg viewBox="0 0 ${width} ${height}"><polyline class="halo" points="${line}"/><polyline class="line" points="${line}"/>${marks}${arrows}${ends}${labels}</svg></figure>` +
      `<p class="key"><b class="start">●</b> começo <b class="end">■</b> fim <b>○</b> uma marca a cada ${seconds(every * fps, fps)}: juntas é devagar, separadas é depressa.</p>` +
      `<ul>${picture.facts.map((fact) => `<li>${escape(fact)}</li>`).join('')}<li>${start === 0 ? 'O tempo conta do começo do vídeo.' : `O tempo conta de quando a camada entra, aos ${seconds(start, fps)} do vídeo.`}</li></ul></section>`;
  }).join('');
  return `<!doctype html><meta charset="utf-8"><style>
body{margin:0;padding:${PAD}px;box-sizing:border-box;width:${WIDTH}px;background:#fff;color:#111;font:400 34px/1.35 "Segoe UI",Arial,sans-serif}
h1{margin:0 0 16px;font-size:48px}section+section{margin-top:36px;border-top:6px solid #111;padding-top:24px}figure{margin:0;position:relative;overflow:hidden;background:#fff;outline:2px solid #999}
img{display:block;width:100%;opacity:.45}svg{position:absolute;inset:0;width:100%;height:100%}polyline{fill:none;stroke-linejoin:round;stroke-linecap:round}.halo{stroke:#fff;stroke-width:${n(14)}}.line{stroke:#0b62c4;stroke-width:${n(6)}}
.mark{fill:#fff;stroke:#0b62c4;stroke-width:${n(5)}}.way{fill:#0b62c4;stroke:#fff;stroke-width:${n(4)}}circle.start{fill:#0a8a3c;stroke:#fff;stroke-width:${n(5)}}rect.end{fill:#c2182b;stroke:#fff;stroke-width:${n(5)}}b.start{color:#0a8a3c}b.end{color:#c2182b}b{font-size:44px}
text{font:700 ${n(38)}px "Segoe UI",Arial,sans-serif;text-anchor:middle;fill:#111;stroke:#fff;stroke-width:${n(12)};paint-order:stroke;stroke-linejoin:round}.key{margin:16px 0 8px}ul{margin:0;padding-left:44px}
</style>${sections}`;
}
