/**
 * Pure math of the layout lint: WCAG luminance and contrast, rectangles, safe
 * areas and line grouping. No DOM, no imports with side effects: the renderer
 * imports this file in Node and the unit tests run it directly.
 */

import { frameFormat, frameFormatForSize, type FrameFormat, type FrameFormatName } from '../frame-formats.ts';
import type { MeasuredStroke, MeasuredText, Point, Quad, Rect } from './types.ts';

export const FRAME_WIDTH = 1080;
export const FRAME_HEIGHT = 1920;
export const FRAME_RECT: Rect = { left: 0, top: 0, right: FRAME_WIDTH, bottom: FRAME_HEIGHT };

/** Margins in layout pixels (docs/index.html#animacao-lint). */
export interface Margins {
  top: number;
  bottom: number;
  left: number;
  right: number;
}

/**
 * Blocking area (error): below it the text is under the platform UI on some
 * network. Unchanged on 15/12/2026: it already sits at the floor of the
 * organic estimates (top 108–180, bottom 320–422, right 120–150) and a
 * blocking rule only moves with a measurement on a real phone.
 */
export const MINIMUM_MARGINS: Margins = { top: 120, bottom: 340, left: 48, right: 130 };
/**
 * Conservative area (warning) for `critical` text, organic Reels/TikTok/Shorts
 * (user decision of 15/12/2026, docs/index.html#animacao-lint): top 200 and
 * bottom 540 (y ≤ 1380). The previous values (top 290, bottom 680, y ≤ 1240)
 * were the Meta/Shorts AD zone, which flagged almost every organic piece.
 * Sides unchanged: left 70, right 200 (x ≤ 880, the measured Reels button
 * column). Changing these numbers only changes lint verdicts, never pixels;
 * the API's lint cache hashes this folder, so old results are recomputed.
 */
export const CONSERVATIVE_MARGINS: Margins = { top: 200, bottom: 540, left: 70, right: 200 };
/** Captions may go down to y 1460 (bottom 460) before the conservative warning: above the collapsed description (Reels ~422, Shorts ~380). */
export const CAPTION_CONSERVATIVE_MARGINS: Margins = { ...CONSERVATIVE_MARGINS, bottom: 460 };
/** Lowest y a critical text may reach without the conservative warning (1380), and a caption (1460); for messages and the Studio guides. */
export const CONSERVATIVE_LIMIT_Y = FRAME_HEIGHT - CONSERVATIVE_MARGINS.bottom;
export const CAPTION_LIMIT_Y = FRAME_HEIGHT - CAPTION_CONSERVATIVE_MARGINS.bottom;

/**
 * The other ruler: what no interface covers in Reels, Meta Ads, TikTok and Shorts at the same time, for a
 * piece that also runs as an ad. Common free area of DESTINATIONS in
 * verticalad/scripts/comum/zones.py (parity checked in tests/captions.test.ts). The lint
 * uses it in place of the conservative area when the document says `destination: "ad"`.
 */
export const AD_FREE_AREA = { left: 120, right: 780, top: 288, bottom: 1248 } as const;
export const AD_MARGINS: Margins = { top: AD_FREE_AREA.top, bottom: FRAME_HEIGHT - AD_FREE_AREA.bottom, left: AD_FREE_AREA.left, right: FRAME_WIDTH - AD_FREE_AREA.right };

/** What the lint of one format compares with. The constants above are the vertical one, by name for who only draws it. */
export interface LintRuler {
  format: FrameFormatName;
  frame: Rect;
  /** Outside it, an error. */
  minimum: Margins;
  /** Outside it, a warning for critical text. */
  conservative: Margins;
  /** The same for a caption. */
  caption: Margins;
}

const insets = ({ width, height }: FrameFormat, area: { left: number; top: number; right: number; bottom: number }): Margins =>
  ({ top: area.top, bottom: height - area.bottom, left: area.left, right: width - area.right });

/**
 * The horizontal has the areas every module shares (formats/formats.json, docs/index.html#formato-video). No button of a
 * network stays over it, so critical text has one limit only, the one that blocks. The caption also keeps inside the
 * sides and above the floor of the caption area, where the bar of the player comes up; higher is a choice of the piece.
 */
function horizontalRuler(format: FrameFormat): LintRuler {
  const text = insets(format, format.textArea!);
  return {
    format: format.name,
    frame: { left: 0, top: 0, right: format.width, bottom: format.height },
    minimum: text,
    conservative: text,
    caption: { ...insets(format, format.captionArea!), top: text.top },
  };
}

export const LINT_RULERS: Readonly<Record<FrameFormatName, LintRuler>> = {
  vertical: { format: 'vertical', frame: FRAME_RECT, minimum: MINIMUM_MARGINS, conservative: CONSERVATIVE_MARGINS, caption: CAPTION_CONSERVATIVE_MARGINS },
  horizontal: horizontalRuler(frameFormat('horizontal')),
};

/** The ruler of a composition, by its size. */
export function lintRuler({ width, height }: { width: number; height: number }): LintRuler {
  const format = frameFormatForSize(width, height);
  if (!format) throw new Error(`lint: ${width} × ${height} não é um formato de vídeo`);
  return LINT_RULERS[format.name];
}

/** F1 decision: text below 24 px and strokes below 3 px block, in both formats: a phone held sideways shows the horizontal at the same scale. */
export const MIN_TEXT_PX = 24;
export const MIN_STROKE_PX = 3;
/**
 * Warning (15/12/2026): `critical` text and captions below 32 px (~11.6 pt on
 * a 6.1" phone, Apple's 11 pt minimum). Secondary and decorative text are
 * exempt: legitimate axis labels and chips sit at 24–30 px. 24 px stays the
 * blocking floor for every role.
 */
export const SMALL_TEXT_WARNING_PX = 32;

/**
 * WCAG 1.4.3 minimums (4.5:1 normal, 3:1 large) with a warning band of +0.5.
 * "Large" in WCAG is 18 pt (24 CSS px) or 14 pt bold (18.66 CSS px) as seen.
 * A 1080-wide frame shown on a ~390 CSS px wide phone is scaled by ~0.36, so
 * large text in frame pixels is ≥ 66 px, or ≥ 52 px with weight ≥ 700.
 */
export const CONTRAST_NORMAL = 4.5;
export const CONTRAST_LARGE = 3;
export const CONTRAST_WARNING_BAND = 0.5;
export const LARGE_TEXT_PX = 66;
export const LARGE_BOLD_TEXT_PX = 52;

export function isLargeText(fontSize: number, fontWeight: number): boolean {
  return fontSize >= LARGE_TEXT_PX || (fontSize >= LARGE_BOLD_TEXT_PX && fontWeight >= 700);
}

export function contrastMinimum(fontSize: number, fontWeight: number): number {
  return isLargeText(fontSize, fontWeight) ? CONTRAST_LARGE : CONTRAST_NORMAL;
}

/** sRGB 8-bit channel to linear light (IEC 61966-2-1, the threshold WCAG 2.2 cites). */
export function channelToLinear(value: number): number {
  const c = value / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

const LINEAR = Float64Array.from({ length: 256 }, (_, value) => channelToLinear(value));

/** WCAG relative luminance of an 8-bit sRGB color, 0 (black) to 1 (white). */
export function relativeLuminance(r: number, g: number, b: number): number {
  return 0.2126 * LINEAR[clampByte(r)] + 0.7152 * LINEAR[clampByte(g)] + 0.0722 * LINEAR[clampByte(b)];
}

/** WCAG contrast ratio, 1 to 21, symmetric. */
export function contrastRatio(l1: number, l2: number): number {
  const light = Math.max(l1, l2);
  const dark = Math.min(l1, l2);
  return (light + 0.05) / (dark + 0.05);
}

function clampByte(value: number): number {
  return value <= 0 ? 0 : value >= 255 ? 255 : Math.round(value);
}

/** Source-over composite of a color with `alpha` (0–1) on an 8-bit background channel, in sRGB as the browser does. */
export function composite(foreground: number, alpha: number, background: number): number {
  return alpha * foreground + (1 - alpha) * background;
}

/** Contrast of a text color (with alpha) over one background pixel. */
export function pixelContrast(color: readonly [number, number, number], alpha: number, background: readonly [number, number, number]): number {
  const fg = relativeLuminance(composite(color[0], alpha, background[0]), composite(color[1], alpha, background[1]), composite(color[2], alpha, background[2]));
  const bg = relativeLuminance(background[0], background[1], background[2]);
  return contrastRatio(fg, bg);
}

/** Value at quantile `q` (0–1) with the lower-rank rule; deterministic for equal inputs. */
export function quantile(values: ArrayLike<number>, q: number): number {
  if (values.length === 0) return Number.NaN;
  const sorted = Array.from(values).sort((a, b) => a - b);
  const index = Math.min(sorted.length - 1, Math.max(0, Math.floor(q * (sorted.length - 1))));
  return sorted[index];
}

export function isEmptyRect(rect: Rect): boolean {
  return !(rect.right > rect.left && rect.bottom > rect.top);
}

export function intersect(a: Rect, b: Rect): Rect {
  return { left: Math.max(a.left, b.left), top: Math.max(a.top, b.top), right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom) };
}

export function union(rects: readonly Rect[]): Rect | null {
  let result: Rect | null = null;
  for (const rect of rects) {
    if (isEmptyRect(rect)) continue;
    result = result
      ? { left: Math.min(result.left, rect.left), top: Math.min(result.top, rect.top), right: Math.max(result.right, rect.right), bottom: Math.max(result.bottom, rect.bottom) }
      : { ...rect };
  }
  return result;
}

/**
 * How far a box goes past each margin, in pixels (0 when inside). The box is
 * compared with the frame inset by the margins: `bottom` is how far it goes
 * below the frame height − margins.bottom.
 */
export function marginOverrun(box: Rect, margins: Margins, frame: Rect = FRAME_RECT): Margins {
  return {
    top: Math.max(0, margins.top - box.top),
    bottom: Math.max(0, box.bottom - (frame.bottom - margins.bottom)),
    left: Math.max(0, margins.left - box.left),
    right: Math.max(0, box.right - (frame.right - margins.right)),
  };
}

export function worstOverrun(overrun: Margins): number {
  return Math.max(overrun.top, overrun.bottom, overrun.left, overrun.right);
}

/** Margins actually left by a box: distance from each frame edge. */
export function marginsOf(box: Rect, frame: Rect = FRAME_RECT): Margins {
  return { top: box.top, bottom: frame.bottom - box.bottom, left: box.left, right: frame.right - box.right };
}

/**
 * Groups the client rects of a text into rendered lines: a rect joins a line
 * when its vertical center falls inside the line's span. Inline fragments of
 * one line (several text nodes, a span) become one box.
 */
export function groupLines(rects: readonly Rect[]): Rect[] {
  const usable = rects.filter((rect) => rect.right - rect.left > 0.5 && rect.bottom - rect.top > 0.5);
  const sorted = [...usable].sort((a, b) => a.top - b.top || a.left - b.left);
  const lines: Rect[] = [];
  for (const rect of sorted) {
    const center = (rect.top + rect.bottom) / 2;
    const line = lines.find((candidate) => center >= candidate.top && center <= candidate.bottom);
    if (line) {
      line.left = Math.min(line.left, rect.left);
      line.right = Math.max(line.right, rect.right);
      line.top = Math.min(line.top, rect.top);
      line.bottom = Math.max(line.bottom, rect.bottom);
    } else {
      lines.push({ ...rect });
    }
  }
  return lines.sort((a, b) => a.top - b.top);
}

/** True when a point is inside a convex quad, whatever its winding (a mirrored text runs the other way). */
export function insideQuad(quad: Quad, x: number, y: number): boolean {
  let side = 0;
  for (let i = 0; i < 4; i++) {
    const a = quad[i];
    const b = quad[(i + 1) % 4];
    const cross = (b.x - a.x) * (y - a.y) - (b.y - a.y) * (x - a.x);
    if (cross === 0) continue;
    if (side !== 0 && Math.sign(cross) !== side) return false;
    side = Math.sign(cross);
  }
  return side !== 0;
}

export function quadBounds(quad: Quad): Rect {
  const xs = quad.map((point) => point.x);
  const ys = quad.map((point) => point.y);
  return { left: Math.min(...xs), top: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys) };
}

/**
 * A tilted text with its real line boxes, `quads[node]` as the browser reports them for each text node (8 numbers per
 * line). The upright box around a tilted line is taller than the line, so the scale also comes from here: how long the
 * sides of the first line are against its height before the transforms (their mean, since perspective shortens one).
 */
export function withQuads(text: MeasuredText, quads: readonly (readonly number[])[][]): MeasuredText {
  const all = quads.map((node) => node.map(readQuad).filter((quad) => !isEmptyRect(quadBounds(quad))));
  const first = all.flat()[0];
  if (!text.tilted || !first || !all[0]?.length) return text;
  const side = (a: number, b: number) => Math.hypot(first[a].x - first[b].x, first[a].y - first[b].y);
  const scale = layoutScale((side(0, 3) + side(1, 2)) / 2, text.tilted.fontHeight);
  return { ...text, quads: all.flat(), fontSize: text.tilted.fontSize * scale, strokeWidth: text.tilted.strokeWidth * scale };
}

function readQuad(n: readonly number[]): Quad {
  return [{ x: n[0], y: n[1] }, { x: n[2], y: n[3] }, { x: n[4], y: n[5] }, { x: n[6], y: n[7] }];
}

/**
 * A tilted border or stroke with its drawn width, from the corners of its element (8 numbers, as the browser reports
 * them). A border keeps its widest side, each one measured across itself: a plate squashed by the projection has thin
 * top and bottom borders and full side ones. An SVG stroke has one width for every direction, so it takes the mean scale
 * (square root of the area ratio) of the projection where the shape is, like the upright rule does with its matrix.
 */
export function withStrokeQuad(stroke: MeasuredStroke, corners: readonly number[]): MeasuredStroke {
  const { tilted } = stroke;
  if (!tilted || corners.length !== 8 || !(tilted.boxWidth > 0) || !(tilted.boxHeight > 0)) return stroke;
  const quad = readQuad(corners);
  const [a, b, c, d] = quad;
  if (tilted.sides) {
    const area = Math.abs((c.x - a.x) * (d.y - b.y) - (d.x - b.x) * (c.y - a.y)) / 2;
    const length = (p: Point, q: Point) => Math.hypot(p.x - q.x, p.y - q.y);
    const across = (one: number, other: number, layout: number) => (one + other === 0 ? 0 : layoutScale(area / ((one + other) / 2), layout));
    const horizontal = tilted.sides.horizontal * across(length(a, b), length(d, c), tilted.boxHeight);
    const vertical = tilted.sides.vertical * across(length(a, d), length(b, c), tilted.boxWidth);
    return { ...stroke, width: Math.max(horizontal, vertical) };
  }
  if (!tilted.mark) return stroke;
  const scale = projectedScale(quad, tilted.mark.x / tilted.boxWidth, tilted.mark.y / tilted.boxHeight);
  return scale === null ? stroke : { ...stroke, width: tilted.mark.width * (scale / Math.sqrt(tilted.boxWidth * tilted.boxHeight)) };
}

/**
 * Square root of the area factor, at the point (u, v), of the projection that takes the unit square to `quad`; null when
 * the corners do not define one. The projection is the usual homography, whose area factor is det / w³.
 */
function projectedScale([a, b, c, d]: Quad, u: number, v: number): number | null {
  const [dx1, dy1, dx2, dy2] = [b.x - c.x, b.y - c.y, d.x - c.x, d.y - c.y];
  const [sx, sy] = [a.x - b.x + c.x - d.x, a.y - b.y + c.y - d.y];
  const base = dx1 * dy2 - dx2 * dy1;
  if (base === 0) return null;
  const g = (sx * dy2 - dx2 * sy) / base;
  const h = (dx1 * sy - sx * dy1) / base;
  const [m11, m12, m13] = [b.x - a.x + g * b.x, d.x - a.x + h * d.x, a.x];
  const [m21, m22, m23] = [b.y - a.y + g * b.y, d.y - a.y + h * d.y, a.y];
  const determinant = m11 * (m22 - m23 * h) - m12 * (m21 - m23 * g) + m13 * (m21 * h - m22 * g);
  const w = g * u + h * v + 1;
  return w > 0 ? Math.sqrt(Math.abs(determinant) / w ** 3) : null;
}

/** Pixels of `rect` outside `clip` (largest per-side amount); 0 when inside. */
export function clipOverrun(rect: Rect, clip: Rect): number {
  return Math.max(0, clip.left - rect.left, rect.right - clip.right, clip.top - rect.top, rect.bottom - clip.bottom);
}

/** Rounds for messages and stable JSON (two decimals). */
export function round2(value: number): number {
  return Math.round(value * 100) / 100;
}

/**
 * Scale the ancestors' transforms apply to an element, from its drawn height
 * (getBoundingClientRect, fractional) and its layout height (offsetHeight).
 * offsetHeight is the layout height ROUNDED to an integer, so a box with a
 * fractional height drawn at scale 1 (the SelectionBox outline around a
 * caption word, 86.7 px tall) reads 0.997 and its 3 px border 2.99 px: a false
 * `lint.stroke.too_thin` (and, for text, a false `lint.text.too_small`). A
 * difference within that rounding (≤ 0.5 px) is not a transform, so the scale
 * is 1; a real scale that close to 1 changes a stroke or a font size by less
 * than 0.5 px / height, under 1% for anything taller than 50 px.
 */
export function layoutScale(drawnHeight: number, layoutHeight: number): number {
  if (!layoutHeight) return 1;
  if (Math.abs(drawnHeight - layoutHeight) <= 0.5) return 1;
  return drawnHeight / layoutHeight;
}
