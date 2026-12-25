/**
 * What the flash rule (motion.ts) does not see and still bothers people sensitive to light (docs/index.html#animacao-lint):
 * vivid red that comes and goes, a flicker within the limit that goes on for too long, and stripes over a large area that
 * flash or sway. Warnings: `lint.flash` is the only one that blocks. Pure and streaming, over every frame of the motion pass.
 *
 * Sources: WCAG 2.3.1 (red flash) and ITU-R BT.1702-3 (duration and patterns).
 */
import { channelToLinear } from './math.ts';
import { FlashDetector, LUMINANCE, MOTION_BLOCK, sceneAt, type BlockGrid } from './motion.ts';
import { LintCodes, type LintIssue, type LintScene, type PixelImage } from './types.ts';

/** WCAG red flash: one of the two colors has R / (R + G + B) of this much, and (R - G - B) × 320 moves more than 20. */
export const RED_SHARE = 0.8;
export const RED_DELTA = 20 / 320;
/** One red flash is an accent; a second one in the same second is a flicker. */
export const RED_MAX_FLASHES = 1;
/** One flash a second or faster counts as flickering, and this is how long it may go on. */
export const SUSTAINED_MAX_SECONDS = 5;
/** Pairs of a light and a dark stripe, and the share of the picture they cover, from which a pattern is one. */
export const STRIPE_MIN_PAIRS = 5;
export const STRIPE_AREA = 0.25;
/** Difference of linear luminance between the two stripes of a pair, as in the flash rule. */
const STRIPE_DELTA = 0.1;
/** Two pairs side by side differ by up to this share of their width: letters and windows differ by more. */
const STRIPE_SPREAD = 0.2;
/** Lines of the picture that are read, in pixels of the capture. */
const STRIPE_STEP = 8;
/** In parts of a pair: less than the first is rest, more than the second is light and dark changing places. */
const STRIPE_REST = 0.03;
const STRIPE_SWAP = 0.4;
/** Times it may flash or turn back within this many seconds. The second time makes it a sway. */
const STRIPE_MAX_TURNS = 1;
const STRIPE_WINDOW_SECONDS = 5;

const LINEAR = Float64Array.from({ length: 256 }, (_, value) => channelToLinear(value));

/** How red each block is: 0 for every color that is not a saturated red. */
export function blockRed(image: PixelImage, block = MOTION_BLOCK): BlockGrid {
  const cols = Math.ceil(image.width / block);
  const rows = Math.ceil(image.height / block);
  const values = new Float32Array(cols * rows);
  const { data, channels, width, height } = image;
  for (let i = 0; i < values.length; i++) {
    const [left, top] = [(i % cols) * block, Math.floor(i / cols) * block];
    const [right, bottom] = [Math.min(left + block, width), Math.min(top + block, height)];
    let [r, g, b] = [0, 0, 0];
    for (let y = top; y < bottom; y++) {
      for (let at = (y * width + left) * channels, end = (y * width + right) * channels; at < end; at += channels) {
        r += LINEAR[data[at]];
        g += LINEAR[data[at + 1]];
        b += LINEAR[data[at + 2]];
      }
    }
    if (r + g + b > 0 && r / (r + g + b) >= RED_SHARE) values[i] = Math.max(0, (r - g - b) / ((right - left) * (bottom - top)));
  }
  return { cols, rows, values };
}

/** The stripes a line crosses: how much of it they cover, the width of a pair and where the first one is, in pairs. */
interface Crossing {
  covered: number;
  pair: number;
  edges: number[];
}

/** The longest run of evenly spaced stripes along a line of luminances. */
export function stripesAlong(line: Float32Array): Crossing | null {
  const edges: number[] = [];
  let [low, high, rising] = [line[0], line[0], true];
  for (let i = 1; i < line.length; i++) {
    const value = line[i];
    if (rising) {
      low = Math.min(low, value);
      if (value - low >= STRIPE_DELTA) {
        edges.push(i);
        [high, rising] = [value, false];
      }
    } else {
      high = Math.max(high, value);
      if (high - value >= STRIPE_DELTA) [low, rising] = [value, true];
    }
  }
  let best: number[] = [];
  let from = 0;
  for (let i = 1; i < edges.length; i++) {
    const width = edges[i] - edges[i - 1];
    const mean = i - 1 > from ? (edges[i - 1] - edges[from]) / (i - 1 - from) : width;
    // One pixel of slack: the edge of a thin stripe falls between two of them.
    if (Math.abs(width - mean) > Math.max(1, mean * STRIPE_SPREAD)) from = i - 1;
    if (i - from + 1 > best.length) best = edges.slice(from, i + 1);
  }
  if (best.length <= STRIPE_MIN_PAIRS) return null;
  const covered = best[best.length - 1] - best[0];
  return { covered, pair: covered / (best.length - 1), edges: best };
}

/** The stripes of the lines read in one direction, and the length of all of them together. */
interface Crossings {
  lines: (Crossing | null)[];
  length: number;
}

/**
 * What the rules of this file read in one frame. It depends on nothing else, so the renderer takes it from several frames
 * at once and keeps this instead of the picture until their turn comes (render/lib/lint.mjs).
 */
export interface LightSample {
  red: BlockGrid;
  across: Crossings;
  down: Crossings;
}

export function lightSample(image: PixelImage): LightSample {
  const { data, channels, width, height } = image;
  const { r, g, b } = LUMINANCE;
  // `line` and `step`: pixels from one line to the next, and from one point of it to the next.
  const crossings = (count: number, length: number, line: number, step: number): Crossings => {
    const lines: (Crossing | null)[] = [];
    const values = new Float32Array(length);
    for (let n = 0; n < Math.floor(count / STRIPE_STEP); n++) {
      let at = (n * STRIPE_STEP + STRIPE_STEP / 2) * line * channels;
      for (let i = 0; i < length; i++, at += step * channels) values[i] = r[data[at]] + g[data[at + 1]] + b[data[at + 2]];
      lines.push(stripesAlong(values));
    }
    return { lines, length: lines.length * length };
  };
  return { red: blockRed(image), across: crossings(height, width, width, 1), down: crossings(width, height, 1, width) };
}

/** Follows the stripes across one direction of the picture. */
class StripeFollower {
  /** Frames where the pattern flashed, swapped light and dark, or turned back. */
  readonly turns: number[] = [];
  private pairs = new Map<number, number>();
  private phases = new Map<number, number>();
  private way = 0;
  private shown = false;
  private seen = false;

  add(frame: number, { lines: found, length }: Crossings): void {
    const share = found.reduce((sum, crossing) => sum + (crossing?.covered ?? 0), 0) / length;
    // Gone only at half the area: a pattern right at the limit would come and go by itself.
    const shows = share >= (this.shown ? STRIPE_AREA / 2 : STRIPE_AREA);
    if (shows !== this.shown) {
      // The first time it appears is not a flash.
      if (this.seen) this.turns.push(frame);
      this.shown = shows;
      this.seen = true;
      if (!shows) this.phases.clear();
    }
    if (!shows) return;
    let [east, north] = [0, 0];
    const phases = new Map<number, number>();
    found.forEach((crossing, i) => {
      if (!crossing) return;
      // Always measured with the first width: a hundredth of difference in it would look like movement at the far end.
      const known = this.pairs.get(i);
      const pair = known !== undefined && Math.abs(known - crossing.pair) < known * 0.1 ? known : crossing.pair;
      if (pair !== known) this.phases.delete(i);
      this.pairs.set(i, pair);
      const phase = meanTurn(crossing.edges.map((edge) => edge / pair));
      phases.set(i, phase);
      const before = this.phases.get(i);
      if (before === undefined) return;
      east += Math.cos((phase - before) * 2 * Math.PI) * crossing.covered;
      north += Math.sin((phase - before) * 2 * Math.PI) * crossing.covered;
    });
    this.phases = phases;
    if (east === 0 && north === 0) return;
    const moved = Math.atan2(north, east) / (2 * Math.PI);
    if (Math.abs(moved) < STRIPE_REST) return;
    if (Math.abs(moved) > STRIPE_SWAP) {
      this.turns.push(frame);
      return;
    }
    if (this.way !== 0 && Math.sign(moved) !== this.way) this.turns.push(frame);
    this.way = Math.sign(moved);
  }
}

/** Mean of places on a circle of length 1. */
function meanTurn(places: readonly number[]): number {
  const [x, y] = places.reduce(([a, b], place) => [a + Math.cos(place * 2 * Math.PI), b + Math.sin(place * 2 * Math.PI)], [0, 0]);
  return Math.atan2(y, x) / (2 * Math.PI);
}

export class LightLint {
  private readonly fps: number;
  private readonly scenes: readonly LintScene[];
  private readonly red: FlashDetector;
  private readonly across = new StripeFollower();
  private readonly down = new StripeFollower();

  constructor(fps: number, scenes: readonly LintScene[]) {
    this.fps = fps;
    this.scenes = scenes;
    this.red = new FlashDetector(fps, { delta: RED_DELTA, darkLimit: Infinity });
  }

  /** Every frame, in order, at the scale of the motion pass. */
  add(frame: number, seen: PixelImage | LightSample): void {
    const { red, across, down } = 'red' in seen ? seen : lightSample(seen);
    this.red.add(frame, red);
    this.across.add(frame, across);
    this.down.add(frame, down);
  }

  /** `flashes`: the transitions the flash rule counted (MotionLint.flashFrames). */
  issues(flashes: readonly number[]): LintIssue[] {
    const issues: LintIssue[] = [];
    const warn = (code: LintIssue['code'], frame: number, message: string, expected: string, actual: string, hint: string) =>
      issues.push({ severity: 'warning', code, path: `/scenes/${sceneAt(this.scenes, frame)}`, frame, message, expected, actual, hint });

    const red = this.red.worstWindow();
    if (red && red.flashes > RED_MAX_FLASHES) {
      warn(LintCodes.flashRed, red.frame, `Vermelho vivo aparece e some ${red.flashes} vezes em 1 s a partir do quadro ${red.frame}: é a cor que mais incomoda quem é sensível à luz.`,
        `≤ ${RED_MAX_FLASHES} por segundo`, `${red.flashes} por segundo`, 'Troque por um vermelho mais escuro ou alaranjado, deixe a troca suave ou diminua a área.');
    }

    let first = 0;
    let longest: [number, number] = [0, 0];
    flashes.forEach((frame, i) => {
      if (i > 0 && frame - flashes[i - 1] > this.fps / 2) first = i;
      if (frame - flashes[first] > longest[1] - longest[0]) longest = [flashes[first], frame];
    });
    const seconds = (longest[1] - longest[0]) / this.fps;
    if (seconds > SUSTAINED_MAX_SECONDS) {
      warn(LintCodes.flashSustained, longest[0], `A tela pisca por ${seconds.toFixed(1)} s seguidos a partir do quadro ${longest[0]}, mesmo dentro do limite por segundo.`,
        `≤ ${SUSTAINED_MAX_SECONDS} s`, `${seconds.toFixed(1)} s`, 'Pare de piscar depois de alguns segundos, diminua a área ou aproxime o claro do escuro.');
    }

    const together = (turns: readonly number[]) => turns.map((frame, i) => turns.slice(i).filter((later) => later - frame < STRIPE_WINDOW_SECONDS * this.fps))
      .reduce((most, some) => (some.length > most.length ? some : most), []);
    const [across, down] = [together(this.across.turns), together(this.down.turns)];
    const stripes = across.length >= down.length ? across : down;
    if (stripes.length > STRIPE_MAX_TURNS) {
      warn(LintCodes.flashStripes, stripes[0], `Listras em boa parte da tela piscam ou mudam de sentido ${stripes.length} vezes em ${STRIPE_WINDOW_SECONDS} s.`,
        `≤ ${STRIPE_MAX_TURNS} vez`, `${stripes.length} vezes`, 'Deixe as listras paradas ou correndo num sentido só, ou diminua o contraste ou a área.');
    }
    return issues;
  }
}
