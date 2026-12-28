/**
 * A dark gradient that takes much of the frame comes out of the MP4 in bands (docs/index.html#animacao-lint): the video
 * keeps the color at half the size and 8 bits, and one of its steps in the dark is wider than what the capture has.
 *
 * Measured on 28/12/2026 against 38 encoded frames: the grounds with a glow over a large area (34% to 89% of the frame here)
 * had bands in 2% to 5% of the picture; a glow with `glowAlpha` 0.06 or `glowRadius` 400 had 1%, as frames with none.
 * `texture.grain` from 0.03 to 0.10 broke the edges of the bands and left them there, so the warning does not offer it.
 *
 * The glow of the kit makes bands too, in every document with the ground of a brand: changing it is up to the user, and the
 * warning would say the same thing in each delivery. So what that ground draws by itself is left out (brand-glow.ts).
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { groundAt, kitGround, type GroundColor } from './brand-glow.ts';
import { sceneAt } from './motion.ts';
import { LintCodes, type LintIssue, type PixelImage } from './types.ts';

/** Side of the cells whose mean color is compared, in px of the frame: the grain and the codec noise are gone at this size. */
export const GRADIENT_CELL = 24;
/** Share of the frame one gradient takes, and how many levels of a channel it crosses, from which its bands are seen. */
export const GRADIENT_SHARE = 0.25;
export const GRADIENT_LEVELS = 15;
/** Levels between two neighbor cells: less is a flat color, more is a gradient too steep for a band to have a width. */
const SLOPE = { min: 0.35, max: 4 };
/** Brightest channel, of 255, that still counts as dark. */
const DARK = 110;
/** Pixels read in each direction: one in this many. */
const STEP = 2;
/** Levels a cell may change beyond what the ground of the brand explains: its pattern, and the rounding of each channel. */
const GROUND_SLACK = 0.75;
/** Levels between the color of a cell and the one the ground gives it, up to which what is seen there is the ground: a grain of 0.10 over it adds 13. */
const GROUND_NEAR = 14;

export interface DarkGradient {
  /** 0 to 1, of the frame. */
  share: number;
  /** Levels, of 255, on the channel that changes the most. */
  levels: number;
}

/** Mean color of the cells of a capture, three numbers each, row by row. */
export interface CellColors {
  cols: number;
  rows: number;
  means: Float64Array;
}

export function cellColors({ data, channels, width, height }: PixelImage): CellColors {
  const cols = Math.floor(width / GRADIENT_CELL);
  const rows = Math.floor(height / GRADIENT_CELL);
  const means = new Float64Array(cols * rows * 3);
  const pixels = (GRADIENT_CELL / STEP) ** 2;
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      let [r, g, b] = [0, 0, 0];
      for (let y = 0; y < GRADIENT_CELL; y += STEP) {
        let at = ((row * GRADIENT_CELL + y) * width + col * GRADIENT_CELL) * channels;
        for (let x = 0; x < GRADIENT_CELL; x += STEP, at += STEP * channels) {
          r += data[at];
          g += data[at + 1];
          b += data[at + 2];
        }
      }
      means.set([r / pixels, g / pixels, b / pixels], (row * cols + col) * 3);
    }
  }

  return { cols, rows, means };
}

function groundCells({ cols, rows }: CellColors, ground: GroundColor): CellColors {
  const means = new Float64Array(cols * rows * 3);
  for (let cell = 0; cell < cols * rows; cell++) means.set(ground(((cell % cols) + 0.5) * GRADIENT_CELL, (Math.floor(cell / cols) + 0.5) * GRADIENT_CELL), cell * 3);
  return { cols, rows, means };
}

/** The largest dark and slow gradient of a capture (without its texts), leaving out what `ground` draws. */
export function darkGradient(cells: CellColors, ground: GroundColor | null = null): DarkGradient {
  const { cols, rows, means } = cells;
  const own = ground && groundCells(cells, ground).means;
  const step = (colors: Float64Array, a: number, b: number, c: number) => Math.abs(colors[a * 3 + c] - colors[b * 3 + c]);
  // A picture over the ground may change as slowly as its glow does: only the color says which of the two is seen.
  const isGround = (cell: number) => own !== null && [0, 1, 2].every((c) => Math.abs(means[cell * 3 + c] - own[cell * 3 + c]) <= GROUND_NEAR);
  const change = (a: number, b: number) => Math.max(...[0, 1, 2].map((c) => {
    const measured = step(means, a, b, c);
    return own && isGround(a) && isGround(b) && measured <= step(own, a, b, c) + GROUND_SLACK ? 0 : measured;
  }));
  const slow = new Uint8Array(cols * rows);
  for (let row = 0; row < rows - 1; row++) {
    for (let col = 0; col < cols - 1; col++) {
      const cell = row * cols + col;
      const slope = Math.max(change(cell, cell + 1), change(cell, cell + cols));
      if (slope >= SLOPE.min && slope <= SLOPE.max && Math.max(...means.subarray(cell * 3, cell * 3 + 3)) <= DARK) slow[cell] = 1;
    }
  }

  let widest: DarkGradient = { share: 0, levels: 0 };
  for (let start = 0; start < slow.length; start++) {
    if (!slow[start]) continue;
    const low = [255, 255, 255];
    const high = [0, 0, 0];
    const pending = [start];
    slow[start] = 0;
    let size = 0;
    while (pending.length > 0) {
      const cell = pending.pop()!;
      size++;
      for (let c = 0; c < 3; c++) {
        low[c] = Math.min(low[c], means[cell * 3 + c]);
        high[c] = Math.max(high[c], means[cell * 3 + c]);
      }
      // The last column and the last row are never slow, so a neighbor is never on the other side of the frame.
      for (const next of [cell - 1, cell + 1, cell - cols, cell + cols]) {
        if (slow[next]) {
          slow[next] = 0;
          pending.push(next);
        }
      }
    }
    const share = size / slow.length;
    if (share > widest.share) widest = { share, levels: Math.max(...high.map((value, c) => value - low[c])) };
  }
  return widest;
}

/** One warning for the whole document: the ground is a choice made once, and repeats from scene to scene. */
export class DarkGradientLint {
  private readonly worst = new Map<number, DarkGradient & { frame: number; layer: number }>();
  private readonly composition: ResolvedComposition;

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
  }

  add(frame: number, cells: CellColors): void {
    const index = sceneAt(this.composition.scenes, frame);
    if (index < 0) return;
    const scene = this.composition.scenes[index];
    const layer = groundAt(scene, frame);
    const ground = layer < 0 ? null : kitGround(this.composition, scene, layer, frame);
    const gradient = darkGradient(cells, ground);
    if (gradient.share < GRADIENT_SHARE || gradient.levels < GRADIENT_LEVELS) return;
    // Beside the glow of the kit the gradient is of something else, and nobody can tell of what.
    if (gradient.share > (this.worst.get(index)?.share ?? 0)) this.worst.set(index, { ...gradient, frame, layer: ground ? -1 : layer });
  }

  issues(): LintIssue[] {
    const scenes = [...this.worst].sort(([, a], [, b]) => b.share - a.share);
    if (scenes.length === 0) return [];
    const [scene, { share, levels, frame, layer: ground }] = scenes[0];
    return [{
      severity: 'warning',
      code: LintCodes.gradientBanding,
      path: ground < 0 ? `/scenes/${scene}` : `/scenes/${scene}/layers/${ground}/props`,
      frame,
      message: `Degradê escuro e largo: no MP4 ele aparece em faixas${scenes.length > 1 ? ` (em ${scenes.length} cenas; esta é a de maior área)` : ''}.`,
      expected: `menos de ${GRADIENT_SHARE * 100}% do quadro num degradê escuro só`,
      actual: `${Math.round(share * 100)}% do quadro, ${Math.round(levels)} níveis de 255`,
      hint: ground < 0
        ? 'Olhe o rascunho renderizado, não a prévia. Um degradê menor ou mais fraco quase não mostra faixas.'
        : 'O brilho deste fundo está maior ou mais forte que o da marca. Olhe o rascunho renderizado, não a prévia. Para reduzir as faixas: tire glowRadius, glowAlpha e glowColor, que volta ao da marca, ou use glowAlpha até 0,06, glowRadius até 400 ou glowCorner "none".',
    }];
  }
}
