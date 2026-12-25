/**
 * Frame-to-frame rules of the layout lint: flashes (WCAG 2.3.1), static
 * segments and the empty first frame. Pure: the renderer captures every frame
 * at reduced size, decodes it and feeds the block luminance grid here.
 *
 * Grid: the motion pass captures at device scale 0.25 (270 × 480) and averages
 * 10 × 10 pixel blocks, so a block covers 40 × 40 layout pixels and the grid is
 * 27 × 48 (48 × 27 in the horizontal, at 480 × 270). Averaging linear luminance per block also removes the film grain of
 * the templates (2 px noise at 6% opacity), which would otherwise make every
 * frame "different".
 */

import { channelToLinear } from './math.ts';
import { LintCodes, type LintIssue, type LintScene, type PixelImage } from './types.ts';

export const MOTION_SCALE = 0.25;
export const MOTION_BLOCK = 10;
/** Layout pixels per block side (MOTION_BLOCK / MOTION_SCALE). */
export const BLOCK_LAYOUT_PX = MOTION_BLOCK / MOTION_SCALE;

/** WCAG 2.3.1 general flash: opposing changes of ≥ 10% of the maximum luminance with the darker state below 0.80. */
export const FLASH_DELTA = 0.1;
export const FLASH_DARK_LIMIT = 0.8;
/**
 * WCAG counts a flash when the changing area is ≥ 25% of any 10° visual field.
 * A phone (~6.5 cm wide) at ~30 cm puts 10° (~5.2 cm) at ~80% of the frame
 * width: an 864 × 864 layout-pixel window, 22 × 22 blocks of 40 px. The
 * transition counts when same-direction changes cover ≥ 25% of some window.
 */
export const FLASH_FIELD_PX = 864;
export const FLASH_AREA_FRACTION = 0.25;
/** More than three flashes in any one second blocks. */
export const MAX_FLASHES_PER_SECOND = 3;

/** A block "changed" when its mean linear luminance moved this much from the segment's first frame. */
export const STATIC_DELTA = 0.02;
/** More than 3 s without visual change is a warning. */
export const STATIC_MAX_SECONDS = 3;

/** First frame counts as "something visible" when ≥ 1% of the blocks differ from the median by ≥ 0.02. */
export const HOOK_DELTA = 0.02;
export const HOOK_MIN_FRACTION = 0.01;

export interface BlockGrid {
  cols: number;
  rows: number;
  /** Mean relative luminance per block, row-major. */
  values: Float32Array;
}

const LINEAR = Float64Array.from({ length: 256 }, (_, value) => channelToLinear(value));
/** What each channel value adds to the relative luminance: read for every pixel of every frame of the video. */
export const LUMINANCE = { r: LINEAR.map((value) => 0.2126 * value), g: LINEAR.map((value) => 0.7152 * value), b: LINEAR.map((value) => 0.0722 * value) } as const;

/** Mean WCAG relative luminance of each `block × block` square; partial edge blocks average what they have. */
export function blockLuminance(image: PixelImage, block = MOTION_BLOCK): BlockGrid {
  const cols = Math.ceil(image.width / block);
  const rows = Math.ceil(image.height / block);
  const sums = new Float64Array(cols * rows);
  const counts = new Uint32Array(cols * rows);
  const { data, channels, width } = image;
  const { r, g, b } = LUMINANCE;
  for (let y = 0, offset = 0; y < image.height; y++) {
    const rowBase = Math.floor(y / block) * cols;
    for (let index = rowBase, x = 0; x < width; index++) {
      const end = Math.min(x + block, width);
      counts[index] += end - x;
      for (; x < end; x++, offset += channels) sums[index] += r[data[offset]] + g[data[offset + 1]] + b[data[offset + 2]];
    }
  }
  const values = new Float32Array(cols * rows);
  for (let index = 0; index < values.length; index++) values[index] = counts[index] > 0 ? sums[index] / counts[index] : 0;
  return { cols, rows, values };
}

export interface FlashWindow {
  /** First frame of the worst one-second window. */
  frame: number;
  /** Flashes (pairs of opposing transitions) in that window. */
  flashes: number;
}

/**
 * Streaming WCAG 2.3.1 general-flash counter over block grids.
 *
 * Per block, a transition is a move of ≥ FLASH_DELTA from the last turning
 * point in the opposite direction, with the darker side below 0.80 (slow fades
 * count too; WCAG does not bound the speed of one change). Per frame, the
 * blocks that completed an up (or down) transition form a mask; the frame has
 * an up (down) transition when the mask covers ≥ 25% of some 10° window.
 * Counted transitions alternate in direction; a flash is a pair of them, so a
 * one-second window with t transitions has t / 2 flashes.
 */
export class FlashDetector {
  private readonly fps: number;
  private readonly delta: number;
  private readonly darkLimit: number;
  private cols = 0;
  private rows = 0;
  private direction: Int8Array = new Int8Array(0);
  private extreme: Float32Array = new Float32Array(0);
  private low: Float32Array = new Float32Array(0);
  private high: Float32Array = new Float32Array(0);
  private lastDirection = 0;
  private readonly transitions: number[] = [];

  /** The limits are those of the general flash; the red one (light.ts) counts with its own. */
  constructor(fps: number, { delta = FLASH_DELTA, darkLimit = FLASH_DARK_LIMIT }: { delta?: number; darkLimit?: number } = {}) {
    this.fps = fps;
    this.delta = delta;
    this.darkLimit = darkLimit;
  }

  add(frame: number, grid: BlockGrid): void {
    if (this.cols === 0) {
      this.cols = grid.cols;
      this.rows = grid.rows;
      const n = grid.values.length;
      this.direction = new Int8Array(n);
      this.extreme = Float32Array.from(grid.values);
      this.low = Float32Array.from(grid.values);
      this.high = Float32Array.from(grid.values);
      return;
    }
    if (grid.cols !== this.cols || grid.rows !== this.rows) throw new Error('lint: grade de blocos mudou de tamanho entre quadros');
    const up = new Uint8Array(grid.values.length);
    const down = new Uint8Array(grid.values.length);
    for (let index = 0; index < grid.values.length; index++) {
      const value = grid.values[index];
      const direction = this.direction[index];
      if (direction === 0) {
        // No turning point yet: compare with the darkest and brightest values seen.
        if (value - this.low[index] >= this.delta && this.low[index] < this.darkLimit) {
          up[index] = 1;
          this.direction[index] = 1;
          this.extreme[index] = value;
        } else if (this.high[index] - value >= this.delta && value < this.darkLimit) {
          down[index] = 1;
          this.direction[index] = -1;
          this.extreme[index] = value;
        } else {
          this.low[index] = Math.min(this.low[index], value);
          this.high[index] = Math.max(this.high[index], value);
        }
      } else if (direction === 1) {
        if (value > this.extreme[index]) this.extreme[index] = value;
        else if (this.extreme[index] - value >= this.delta && value < this.darkLimit) {
          down[index] = 1;
          this.direction[index] = -1;
          this.extreme[index] = value;
        }
      } else {
        if (value < this.extreme[index]) this.extreme[index] = value;
        else if (value - this.extreme[index] >= this.delta && this.extreme[index] < this.darkLimit) {
          up[index] = 1;
          this.direction[index] = 1;
          this.extreme[index] = value;
        }
      }
    }
    if (this.coversField(up)) this.count(frame, 1);
    if (this.coversField(down)) this.count(frame, -1);
  }

  private count(frame: number, direction: number): void {
    // Only alternating transitions form flashes; two "up" frames in a row are one long change.
    if (direction === this.lastDirection) return;
    this.lastDirection = direction;
    this.transitions.push(frame);
  }

  /** True when some field-sized window of the grid has ≥ 25% of its blocks set. */
  private coversField(mask: Uint8Array): boolean {
    const side = Math.max(1, Math.round(FLASH_FIELD_PX / BLOCK_LAYOUT_PX));
    const width = Math.min(side, this.cols);
    const height = Math.min(side, this.rows);
    const needed = FLASH_AREA_FRACTION * width * height;
    // Summed-area table of the mask.
    const stride = this.cols + 1;
    const table = new Uint32Array(stride * (this.rows + 1));
    let any = false;
    for (let y = 0; y < this.rows; y++) {
      let row = 0;
      for (let x = 0; x < this.cols; x++) {
        row += mask[y * this.cols + x];
        table[(y + 1) * stride + x + 1] = table[y * stride + x + 1] + row;
      }
      if (row > 0) any = true;
    }
    if (!any) return false;
    for (let y = 0; y + height <= this.rows; y++) {
      for (let x = 0; x + width <= this.cols; x++) {
        const sum = table[(y + height) * stride + x + width] - table[y * stride + x + width] - table[(y + height) * stride + x] + table[y * stride + x];
        if (sum >= needed) return true;
      }
    }
    return false;
  }

  /** Frames where a counted transition happened, in order. */
  get transitionFrames(): readonly number[] {
    return this.transitions;
  }

  /** Worst one-second window (fps consecutive frames), or null without transitions. */
  worstWindow(): FlashWindow | null {
    if (this.transitions.length === 0) return null;
    let best: FlashWindow | null = null;
    let start = 0;
    for (let end = 0; end < this.transitions.length; end++) {
      while (this.transitions[end] - this.transitions[start] >= this.fps) start++;
      const flashes = (end - start + 1) / 2;
      if (!best || flashes > best.flashes) best = { frame: this.transitions[start], flashes };
    }
    return best;
  }
}

export interface StaticSegment {
  startFrame: number;
  /** Exclusive. */
  endFrame: number;
}

/** Largest block change between two grids of the same size. */
export function maxBlockDelta(a: BlockGrid, b: BlockGrid): number {
  let max = 0;
  for (let index = 0; index < a.values.length; index++) {
    const delta = Math.abs(a.values[index] - b.values[index]);
    if (delta > max) max = delta;
  }
  return max;
}

/**
 * Streaming detector of runs without visual change. Each frame is compared with
 * the first frame of the current run (not with the previous frame), so a slow
 * drift that adds up to a visible change ends the run too.
 */
export class StaticDetector {
  private anchor: BlockGrid | null = null;
  private start = 0;
  private last = -1;
  private readonly segments: StaticSegment[] = [];

  add(frame: number, grid: BlockGrid): void {
    if (!this.anchor || maxBlockDelta(this.anchor, grid) >= STATIC_DELTA) {
      if (this.anchor) this.segments.push({ startFrame: this.start, endFrame: frame });
      this.anchor = { cols: grid.cols, rows: grid.rows, values: Float32Array.from(grid.values) };
      this.start = frame;
    }
    this.last = frame;
  }

  /** Every run, including the open one, in order. */
  runs(): StaticSegment[] {
    return this.anchor ? [...this.segments, { startFrame: this.start, endFrame: this.last + 1 }] : [];
  }

  /** Runs longer than `maxFrames`. */
  longerThan(maxFrames: number): StaticSegment[] {
    return this.runs().filter((run) => run.endFrame - run.startFrame > maxFrames);
  }
}

/** Fraction of blocks whose luminance differs from the grid median by at least HOOK_DELTA. */
export function contentFraction(grid: BlockGrid): number {
  if (grid.values.length === 0) return 0;
  const sorted = Float32Array.from(grid.values).sort();
  const median = sorted[Math.floor((sorted.length - 1) / 2)];
  let count = 0;
  for (const value of grid.values) if (Math.abs(value - median) >= HOOK_DELTA) count++;
  return count / grid.values.length;
}

/** Index of the scene that shows `frame` (the last one when past the end). */
export function sceneAt(scenes: readonly LintScene[], frame: number): number {
  const index = scenes.findIndex((scene) => frame >= scene.startFrame && frame < scene.endFrame);
  return index === -1 ? Math.max(0, scenes.length - 1) : index;
}

/**
 * Flash, static-segment and first-frame rules over every frame of the motion
 * pass, fed in frame order (0, 1, 2, …).
 */
export class MotionLint {
  private readonly fps: number;
  private readonly scenes: readonly LintScene[];
  private readonly flash: FlashDetector;
  private readonly still = new StaticDetector();
  private first: BlockGrid | null = null;
  private next = 0;

  constructor(fps: number, scenes: readonly LintScene[]) {
    this.fps = fps;
    this.scenes = scenes;
    this.flash = new FlashDetector(fps);
  }

  add(frame: number, grid: BlockGrid): void {
    // The detectors compare consecutive frames: a gap would hide a flash.
    if (frame !== this.next) throw new Error(`lint: quadro ${frame} fora de ordem (esperado ${this.next})`);
    this.next++;
    if (frame === 0) this.first = grid;
    this.flash.add(frame, grid);
    this.still.add(frame, grid);
  }

  get frames(): number {
    return this.next;
  }

  get flashWindow(): FlashWindow | null {
    return this.flash.worstWindow();
  }

  /** Frames where the flash rule counted a change between light and dark. */
  get flashFrames(): readonly number[] {
    return this.flash.transitionFrames;
  }

  /** `firstFrameHasText` comes from the layout pass (frame 0 is always sampled). */
  issues(firstFrameHasText: boolean): LintIssue[] {
    const issues: LintIssue[] = [];
    const window = this.flash.worstWindow();
    if (window && window.flashes > MAX_FLASHES_PER_SECOND) {
      const scene = sceneAt(this.scenes, window.frame);
      issues.push({
        severity: 'error',
        code: LintCodes.flash,
        path: `/scenes/${scene}`,
        frame: window.frame,
        message: `${window.flashes} flashes em 1 s a partir do quadro ${window.frame}; o limite da WCAG 2.3.1 é 3 por segundo.`,
        expected: `≤ ${MAX_FLASHES_PER_SECOND} flashes por segundo`,
        actual: `${window.flashes} flashes por segundo`,
        hint: 'Espace os cortes ou as piscadas entre claro e escuro, ou reduza a diferença de luminância ou a área que pisca.',
      });
    }
    const maxFrames = Math.round(STATIC_MAX_SECONDS * this.fps);
    for (const run of this.still.longerThan(maxFrames)) {
      const scene = sceneAt(this.scenes, run.startFrame);
      const seconds = Math.round(((run.endFrame - run.startFrame) / this.fps) * 100) / 100;
      issues.push({
        severity: 'warning',
        code: LintCodes.staticSegment,
        path: `/scenes/${scene}`,
        frame: run.startFrame,
        message: `Nenhuma mudança visual por ${seconds} s (quadros ${run.startFrame}–${run.endFrame - 1}).`,
        expected: `≤ ${STATIC_MAX_SECONDS} s sem mudança`,
        actual: `${seconds} s`,
        hint: 'Acrescente movimento (contador, linha, zoom lento) ou encurte a cena.',
      });
    }
    if (this.first && !firstFrameHasText && contentFraction(this.first) < HOOK_MIN_FRACTION) {
      issues.push({
        severity: 'warning',
        code: LintCodes.hookEmptyFirstFrame,
        path: '/scenes/0',
        frame: 0,
        message: 'O primeiro quadro não mostra texto nem elemento principal; o gancho precisa estar na tela desde o quadro 0.',
        expected: 'texto ou elemento visível no quadro 0',
        actual: 'quadro 0 vazio',
        hint: 'Faça o título ou o valor aparecer já no quadro 0, sem entrada a partir do vazio.',
      });
    }
    return issues;
  }
}
