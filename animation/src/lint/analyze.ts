/**
 * Layout rules of the lint over measured frames (docs/index.html#animacao-lint).
 * Pure and streaming: the renderer adds one sampled frame at a time (the
 * measurement and the capture with the text hidden) and asks for the issues at
 * the end, so no full-size capture has to stay in memory.
 *
 * One issue per (code, path, text ordinal): the worst occurrence is kept and
 * its frame is reported, so an agent can fetch that PNG and see the problem.
 *
 * Animated entrances: a text that scales or fades in is small or faint for a
 * few frames. Size uses the largest size the text reaches; contrast only looks
 * at samples where the text is near its own full size and opacity. The safe
 * area and overflow are checked at every sample where the text is visible:
 * a text under the platform UI for part of its life is still under it, with
 * TWO exceptions: the transient scale-in (isEntranceOvershoot below), where a
 * text that slams in larger than it settles (the story.myth-truth stamp enters
 * at 2.4×) is judged by its settled samples, not by the oversized first one;
 * and the passage of a text that a motion.move, or its own element, brings from
 * outside the screen or takes there (passage.ts).
 */

import {
  AD_FREE_AREA,
  AD_MARGINS,
  CONTRAST_WARNING_BAND,
  LINT_RULERS,
  MIN_STROKE_PX,
  MIN_TEXT_PX,
  SMALL_TEXT_WARNING_PX,
  clipOverrun,
  contrastMinimum,
  insideQuad,
  intersect,
  isEmptyRect,
  marginOverrun,
  marginsOf,
  pixelContrast,
  quadBounds,
  quantile,
  round2,
  union,
  worstOverrun,
  type LintRuler,
  type Margins,
} from './math.ts';
import { PASSAGE_MAX_FRAMES, REST_MIN_FRAMES, isAtRest, isPassage, type LayerMotion } from './passage.ts';
import type { Destination } from '../composition/types.ts';
import type { TextRole } from '../runtime/text-marks.ts';
import { LintCodes, type FrameMeasurement, type LintIssue, type MeasuredStroke, type MeasuredText, type PixelImage, type Rect } from './types.ts';

/** A text counts as visible from this effective alpha (color alpha × opacity). */
export const VISIBLE_ALPHA = 0.1;
/** Contrast is judged at samples where alpha and size are at least this share of the text's maximum. */
export const SETTLED_FRACTION = 0.9;
/** Share of the background pixels that may be below the reported contrast (a thin line behind the text does not decide it). */
export const CONTRAST_QUANTILE = 0.1;
/** Pixel step when sampling the background behind a text. */
export const CONTRAST_STEP = 2;
/** Clipping tolerance in pixels (subpixel layout). */
export const CLIP_TOLERANCE = 1;
// Safe areas also tolerate 1 px: line boxes are advance boxes at subpixel positions (a centered tick label at x 47.76),
// wider than the ink, so a sub-pixel overrun is a rounding artifact, not text under the platform UI.
export const SAFE_AREA_TOLERANCE = 1;
/**
 * Transient scale-in (F6, false positive found by the composer Skill on
 * 15/12/2026): the story.myth-truth stamp enters at 2.4× and settles at 1×
 * within 6 frames; the API samples every 10th frame, so a sample right after
 * `stampAt` saw the oversized stamp past the minimum safe area although the
 * stamp never rests there. A sample is an entrance overshoot, skipped by the
 * two safe-area rules only, when ALL of these hold:
 * - it is within ENTRANCE_WINDOW_FRAMES of the text's first visible sample
 *   (an entrance, never a hold or an exit);
 * - a later sample at most ENTRANCE_SETTLE_FRAMES after it draws the text at
 *   a size SCALE_TOLERANCE smaller (the text shrinks to its settled size);
 * and that later, settled sample is still checked. Settled content is never
 * exempt: a text that holds an oversized size for longer than the window, or
 * grows, or moves without scaling, is judged at every sample as before.
 */
export const ENTRANCE_WINDOW_FRAMES = 12;
export const ENTRANCE_SETTLE_FRAMES = 15;
export const SCALE_TOLERANCE = 0.02;

interface TextSample {
  frame: number;
  alpha: number;
  fontSize: number;
  fontWeight: number;
  contrast: number | null;
}

interface Worst {
  value: number;
  frame: number;
  detail: string;
  /** Safe areas: it goes past a side margin more than past the top or the bottom one. */
  sideways?: boolean;
  /** Safe areas: its element carries it, and it is over the margin only while it moves. */
  passing?: boolean;
}

/** Safe-area result of one sample, kept until issues() because the entrance rule needs the later samples. */
interface Placement {
  frame: number;
  fontSize: number;
  /** Overrun of the minimum area (0 when inside, within the tolerance). */
  minimum: number;
  /** Overrun of the conservative area (in an ad, of the area no interface covers), only for critical/caption text inside the minimum area. */
  conservative: number;
  detail: string;
  sideways: boolean;
  /** Whole text, clips aside. */
  bounds: Rect;
}

interface TextRecord {
  path: string;
  placePath: string;
  /** Prop to change when the text goes over a side margin. */
  sidePath: string;
  /** Prop with the duration of the movement, when the element carries the text (`moves` of its mark). */
  movesPath: string | null;
  label: string;
  role: MeasuredText['role'];
  motion: LayerMotion | null;
  samples: TextSample[];
  placements: Placement[];
  minimum: Worst | null;
  conservative: Worst | null;
  clipped: Worst | null;
  lines: Worst | null;
  maxLines: number | null;
  stroke: Worst | null;
}

interface StrokeRecord {
  path: string;
  label: string;
  width: Worst | null;
}

/** `/scenes/i/props` or `/scenes/i/layers/j/props`. */
export function propsPath(scene: number, layer: number | null): string {
  return `/scenes/${scene}` + (layer === null ? '' : `/layers/${layer}`) + '/props';
}

export function textPath(text: Pick<MeasuredText, 'scene' | 'layer' | 'prop'>): string {
  return propsPath(text.scene, text.layer) + (text.prop ?? '');
}

/** Of a copy, the rule says where it is. */
export function placePath(text: Pick<MeasuredText, 'scene' | 'layer' | 'prop' | 'place' | 'copy'>): string {
  if (text.copy) return propsPath(text.scene, text.copy.layer) + '/rule/place';
  return propsPath(text.scene, text.layer) + (text.place ?? text.prop ?? '');
}

/** What tells apart the same text in two copies of a pattern; empty outside one. */
export const copyKey = ({ copy }: Pick<MeasuredText, 'copy'>) => (copy ? `@${copy.layer}:${copy.index}` : '');

function quote(text: string): string {
  return '"' + (text.length > 40 ? text.slice(0, 39) + '…' : text) + '"';
}

function describeMargins(margins: Margins): string {
  return `topo ${Math.round(margins.top)}, base ${Math.round(margins.bottom)}, esquerda ${Math.round(margins.left)}, direita ${Math.round(margins.right)} px`;
}

function keep(current: Worst | null, value: number, frame: number, detail: string, marks: Pick<Worst, 'sideways' | 'passing'> = {}): Worst {
  return !current || value > current.value ? { value, frame, detail, ...marks } : current;
}

/** Background pixels behind the line boxes, every CONTRAST_STEP pixels, as per-pixel contrast with the text color. */
export function textContrast(text: MeasuredText, alpha: number, background: PixelImage, frame: Rect = LINT_RULERS.vertical.frame): number | null {
  const values: number[] = [];
  const color: [number, number, number] = [text.color[0], text.color[1], text.color[2]];
  const scaleX = background.width / frame.right;
  const scaleY = background.height / frame.bottom;
  // A tilted text is read against what is behind its own slanted lines, not behind the upright box around them.
  const areas = text.quads?.map((quad) => ({ box: quadBounds(quad), quad })) ?? text.lines.map((line) => ({ box: line, quad: null }));
  for (const { box: line, quad } of areas) {
    let box = intersect(line, frame);
    if (text.clip) box = intersect(box, text.clip);
    if (isEmptyRect(box)) continue;
    const x0 = Math.floor(box.left * scaleX);
    const x1 = Math.ceil(box.right * scaleX);
    const y0 = Math.floor(box.top * scaleY);
    const y1 = Math.ceil(box.bottom * scaleY);
    for (let y = y0; y < Math.min(y1, background.height); y += CONTRAST_STEP) {
      for (let x = x0; x < Math.min(x1, background.width); x += CONTRAST_STEP) {
        if (quad && !insideQuad(quad, (x + 0.5) / scaleX, (y + 0.5) / scaleY)) continue;
        const offset = (y * background.width + x) * background.channels;
        values.push(pixelContrast(color, alpha, [background.data[offset], background.data[offset + 1], background.data[offset + 2]]));
      }
    }
  }
  return values.length === 0 ? null : quantile(values, CONTRAST_QUANTILE);
}

/** The prop to change for a text over a margin: the duration of the movement, when its element was carrying it there. */
function overrunPath(record: TextRecord, worst: Worst): string {
  return worst.passing && record.movesPath ? record.movesPath : worst.sideways ? record.sidePath : record.placePath;
}

function passageHint(path: string): string {
  return `O elemento traz este texto de fora da tela, ou o leva para fora: ele pode cruzar a margem por até ${PASSAGE_MAX_FRAMES} quadros e tem de parar dentro da área por ${REST_MIN_FRAMES} ou mais. Diminua ${path}, ou deixe o texto mais tempo parado.`;
}

const alphaOf = (text: MeasuredText) => text.color[3] * text.opacity;

type SidePlace = (text: Pick<MeasuredText, 'scene' | 'layer' | 'prop' | 'place'>) => string | null;

export class LayoutLint {
  private readonly texts = new Map<string, TextRecord>();
  private readonly strokes = new Map<string, StrokeRecord>();
  private firstFrameText = false;
  private firstFrameMeasured = false;
  private readonly sidePlace: SidePlace;
  private readonly destination: Destination;
  private readonly motionOf: (text: MeasuredText) => LayerMotion | null;
  private readonly ruler: LintRuler;

  /**
   * `sidePlace`: the prop that moves a text sideways (horizontal-place.ts); without it, the place its mark names.
   * `destination`: the one of the document, which picks the ruler of the warning.
   * `motionOf`: how a motion.move, or its own element, carries a text (passage.ts); without it, no passage is known.
   * `ruler`: the one of the format (math.ts).
   */
  constructor(sidePlace: SidePlace = () => null, destination: Destination = 'organic', motionOf: (text: MeasuredText) => LayerMotion | null = () => null, ruler: LintRuler = LINT_RULERS.vertical) {
    this.sidePlace = sidePlace;
    this.destination = destination;
    this.motionOf = motionOf;
    this.ruler = ruler;
  }

  private margins(role: TextRole): Margins {
    return this.destination === 'ad' ? AD_MARGINS : role === 'caption' ? this.ruler.caption : this.ruler.conservative;
  }

  /**
   * What the contrast rule reads in the capture of one frame, one number per text. It depends on that frame alone, so the
   * renderer takes it from several frames at once and lets the picture go before `add`, which wants them in order.
   */
  contrasts(texts: readonly MeasuredText[], background: PixelImage): (number | null)[] {
    return texts.map((text) => (text.role === 'decorative' || !this.shown(text) ? null : textContrast(text, alphaOf(text), background, this.ruler.frame)));
  }

  /**
   * Adds one sampled frame. `background` is the capture of the same frame with
   * every text made transparent, or its `contrasts` (null skips contrast for this frame).
   */
  add(measurement: FrameMeasurement, background: PixelImage | readonly (number | null)[] | null): void {
    const contrasts = background && 'data' in background ? this.contrasts(measurement.texts, background) : background;
    measurement.texts.forEach((text, i) => this.addText(measurement.frame, text, contrasts?.[i] ?? null));
    for (const stroke of measurement.strokes) this.addStroke(measurement.frame, stroke);
  }

  /** True when the first frame (frame 0) was measured and showed some visible text. */
  get firstFrameHasText(): boolean {
    return this.firstFrameText;
  }

  get firstFrameWasMeasured(): boolean {
    return this.firstFrameMeasured;
  }

  /** The box of a text and the part of it that is seen, or null when nothing of it is. */
  private shown(text: MeasuredText): { bounds: Rect; visible: Rect } | null {
    const bounds = union(text.lines);
    if (!bounds || alphaOf(text) < VISIBLE_ALPHA) return null;
    const visible = text.clip ? intersect(bounds, text.clip) : bounds;
    return isEmptyRect(intersect(visible, this.ruler.frame)) ? null : { bounds, visible };
  }

  private addText(frame: number, text: MeasuredText, contrast: number | null): void {
    if (frame === 0) this.firstFrameMeasured = true;
    const shown = this.shown(text);
    if (!shown) return;
    const { bounds, visible } = shown;
    if (frame === 0) this.firstFrameText = true;

    const path = textPath(text);
    const key = `${path}#${text.ordinal}${copyKey(text)}`;
    let record = this.texts.get(key);
    if (!record) {
      record = {
        path,
        placePath: placePath(text),
        sidePath: placePath({ ...text, place: this.sidePlace(text) ?? text.place }),
        movesPath: text.moves === undefined ? null : propsPath(text.scene, text.layer) + text.moves,
        label: quote(text.text) + (text.copy ? ` da cópia ${text.copy.index}` : ''),
        role: text.role,
        motion: this.motionOf(text),
        samples: [],
        placements: [],
        minimum: null,
        conservative: null,
        clipped: null,
        lines: null,
        maxLines: text.maxLines,
        stroke: null,
      };
      this.texts.set(key, record);
    }

    // Safe areas: the visible part of the text (an ancestor clip hides the rest; that is an overflow).
    // Judged in issues(), after the entrance rule has seen the later samples.
    let overrun = marginOverrun(visible, this.ruler.minimum, this.ruler.frame);
    const minimum = worstOverrun(overrun);
    let conservative = 0;
    if (minimum <= SAFE_AREA_TOLERANCE && (text.role === 'critical' || text.role === 'caption')) {
      overrun = marginOverrun(visible, this.margins(text.role), this.ruler.frame);
      conservative = worstOverrun(overrun);
    }
    record.placements.push({
      frame,
      fontSize: text.fontSize,
      minimum: minimum > SAFE_AREA_TOLERANCE ? minimum : 0,
      conservative: conservative > SAFE_AREA_TOLERANCE ? conservative : 0,
      detail: describeMargins(marginsOf(visible, this.ruler.frame)),
      sideways: Math.max(overrun.left, overrun.right) > Math.max(overrun.top, overrun.bottom),
      bounds,
    });

    // Overflow: lines cut by an ancestor (inside the frame; the frame edge is the safe area's job) and wrapped lines over maxLines.
    if (text.clip) {
      let worst = 0;
      for (const line of text.lines) worst = Math.max(worst, clipOverrun(intersect(line, this.ruler.frame), text.clip));
      if (worst > CLIP_TOLERANCE) record.clipped = keep(record.clipped, worst, frame, `${round2(worst)} px cortados`);
    }
    if (text.maxLines !== null && text.lines.length > text.maxLines) {
      record.lines = keep(record.lines, text.lines.length, frame, `${text.lines.length} linhas`);
    }
    if (text.strokeWidth > 0) record.stroke = keep(record.stroke, text.strokeWidth, frame, `${round2(text.strokeWidth)} px`);

    record.samples.push({ frame, alpha: alphaOf(text), fontSize: text.fontSize, fontWeight: text.fontWeight, contrast });
  }

  private addStroke(frame: number, stroke: MeasuredStroke): void {
    if (stroke.opacity < VISIBLE_ALPHA || stroke.width <= 0 || isEmptyRect(intersect(stroke.bounds, this.ruler.frame))) return;
    const path = propsPath(stroke.scene, stroke.layer);
    const key = `${path}#${stroke.kind}:${stroke.tag}:${stroke.ordinal}${copyKey(stroke)}`;
    let record = this.strokes.get(key);
    if (!record) {
      record = { path, label: stroke.kind === 'svg' ? `traço SVG <${stroke.tag}>` : `borda de <${stroke.tag}>`, width: null };
      this.strokes.set(key, record);
    }
    // Keep the widest sample: a stroke that grows in is judged at its full width.
    record.width = keep(record.width, stroke.width, frame, `${round2(stroke.width)} px`);
  }

  issues(): LintIssue[] {
    const { frame, minimum } = this.ruler;
    const vertical = this.ruler.format === 'vertical';
    const size = `${frame.right} × ${frame.bottom}`;
    const [floor, side] = [frame.bottom - minimum.bottom, frame.right - minimum.right];
    for (const record of this.texts.values()) settleSafeAreas(record, this.margins(record.role), this.ruler);
    const issues: LintIssue[] = [];
    const seen = new Set<string>();
    const push = (issue: LintIssue) => {
      // Two texts with the same prop (axis labels) give one issue per code and path: the worst one.
      const key = `${issue.code}|${issue.path}`;
      if (seen.has(key)) return;
      seen.add(key);
      issues.push(issue);
    };
    const ordered = [...this.texts.values()];
    // Worst first, so the deduplication above keeps the worst occurrence.
    const byWorst = (pick: (record: TextRecord) => Worst | null) =>
      ordered.filter((record) => pick(record)).sort((a, b) => pick(b)!.value - pick(a)!.value || pick(a)!.frame - pick(b)!.frame);

    for (const record of byWorst((r) => r.minimum)) {
      const worst = record.minimum!;
      const path = overrunPath(record, worst);
      push({
        severity: 'error',
        code: LintCodes.safeAreaMinimum,
        path,
        frame: worst.frame,
        message: `Texto ${record.label} fora da área segura mínima: passa ${round2(worst.value)} px da margem.`,
        expected: describeMargins(minimum) + ' ou mais',
        actual: worst.detail,
        hint: worst.passing ? passageHint(path) : `Altere ${path} para trazer o texto para dentro da área mínima; ${vertical
          ? `abaixo de y ${floor} ou à direita de x ${side} ele fica sob a interface das redes.`
          : `na tela deitada ela vai de x ${minimum.left} a ${side} e de y ${minimum.top} a ${floor}.`}`,
      });
    }
    for (const record of byWorst((r) => r.conservative)) {
      const worst = record.conservative!;
      const ad = this.destination === 'ad';
      push({
        severity: 'warning',
        code: ad ? LintCodes.safeAreaAd : LintCodes.safeAreaConservative,
        path: overrunPath(record, worst),
        frame: worst.frame,
        message: `Texto ${record.label} fora da área ${ad ? 'livre do anúncio' : 'segura conservadora'}: passa ${round2(worst.value)} px da margem.`,
        expected: describeMargins(this.margins(record.role)) + ' ou mais',
        actual: worst.detail,
        hint: worst.passing
          ? passageHint(overrunPath(record, worst))
          : ad
          ? `Aviso: o documento tem destination "ad". Fora de x ${AD_FREE_AREA.left} a ${AD_FREE_AREA.right} e y ${AD_FREE_AREA.top} a ${AD_FREE_AREA.bottom}, a interface de anúncio de Reels, Meta Ads, TikTok ou Shorts pode cobrir o texto.`
          : !vertical
          ? `Aviso: na tela deitada a legenda fica de x ${this.ruler.caption.left} a ${frame.right - this.ruler.caption.right} e até y ${frame.bottom - this.ruler.caption.bottom}, acima da barra do player.`
          : `Aviso: a área conservadora é a zona orgânica de Reels, TikTok e Shorts (texto crítico até y ${frame.bottom - this.ruler.conservative.bottom}; legendas até y ${frame.bottom - this.ruler.caption.bottom}). Texto de apoio pode ser marcado com o papel secondary no elemento.`,
      });
    }
    for (const record of byWorst((r) => r.clipped)) {
      const worst = record.clipped!;
      push({
        severity: 'error',
        code: LintCodes.textOverflow,
        path: record.path,
        frame: worst.frame,
        message: `Texto ${record.label} cortado pela caixa do elemento (${worst.detail}).`,
        expected: 'texto inteiro visível',
        actual: worst.detail,
        hint: `Encurte o texto em ${record.path} ou use um tamanho menor.`,
      });
    }
    for (const record of byWorst((r) => r.lines)) {
      const worst = record.lines!;
      push({
        severity: 'error',
        code: LintCodes.textOverflow,
        path: record.path,
        frame: worst.frame,
        message: `Texto ${record.label} quebrou em ${worst.value} linhas; o máximo de ${record.path} é ${record.maxLines}.`,
        expected: `até ${record.maxLines} linha(s)`,
        actual: worst.detail,
        hint: `Encurte o texto em ${record.path}; a contagem é das linhas desenhadas, depois da quebra automática.`,
      });
    }
    for (const record of ordered) {
      if (record.samples.length === 0) continue;
      const largest = record.samples.reduce((best, sample) => (sample.fontSize > best.fontSize ? sample : best));
      if (largest.fontSize < MIN_TEXT_PX) {
        push({
          severity: 'error',
          code: LintCodes.textTooSmall,
          path: record.path,
          frame: largest.frame,
          message: `Texto ${record.label} desenhado com ${round2(largest.fontSize)} px; o mínimo em ${size} é ${MIN_TEXT_PX} px.`,
          expected: `≥ ${MIN_TEXT_PX} px`,
          actual: `${round2(largest.fontSize)} px`,
          hint: 'Aumente o tamanho na prop do elemento ou encurte o texto, que o template reduz quando é longo.',
        });
      } else if (largest.fontSize < SMALL_TEXT_WARNING_PX && (record.role === 'critical' || record.role === 'caption')) {
        push({
          severity: 'warning',
          code: LintCodes.textSmall,
          path: record.path,
          frame: largest.frame,
          message: `Texto ${record.label} (${record.role === 'caption' ? 'legenda' : 'crítico'}) desenhado com ${round2(largest.fontSize)} px; abaixo de ${SMALL_TEXT_WARNING_PX} px fica difícil de ler no celular.`,
          expected: `≥ ${SMALL_TEXT_WARNING_PX} px para texto crítico e legenda (bloqueia abaixo de ${MIN_TEXT_PX} px)`,
          actual: `${round2(largest.fontSize)} px`,
          hint: 'Aviso: aumente o tamanho na prop do elemento, ou marque o texto de apoio com o papel secondary no elemento.',
        });
      }
      if (record.stroke && record.stroke.value < MIN_STROKE_PX) {
        push({
          severity: 'error',
          code: LintCodes.strokeTooThin,
          path: record.path,
          frame: record.stroke.frame,
          message: `Contorno do texto ${record.label} com ${record.stroke.detail}; traços abaixo de ${MIN_STROKE_PX} px somem na compressão.`,
          expected: `≥ ${MIN_STROKE_PX} px`,
          actual: record.stroke.detail,
        });
      }
    }
    for (const issue of this.contrastIssues(ordered)) push(issue);
    for (const record of [...this.strokes.values()].sort((a, b) => (a.width?.value ?? 0) - (b.width?.value ?? 0))) {
      const worst = record.width;
      if (!worst || worst.value >= MIN_STROKE_PX) continue;
      push({
        severity: 'error',
        code: LintCodes.strokeTooThin,
        path: record.path,
        frame: worst.frame,
        message: `${record.label} com ${worst.detail}; traços abaixo de ${MIN_STROKE_PX} px em ${size} somem na compressão.`,
        expected: `≥ ${MIN_STROKE_PX} px`,
        actual: worst.detail,
        hint: 'Engrosse o traço no elemento (a largura é medida depois das transformações).',
      });
    }
    return issues;
  }

  private contrastIssues(records: TextRecord[]): LintIssue[] {
    const found: { margin: number; issue: LintIssue }[] = [];
    for (const record of records) {
      const measured = record.samples.filter((sample) => sample.contrast !== null);
      if (measured.length === 0) continue;
      const maxAlpha = Math.max(...measured.map((sample) => sample.alpha));
      const maxSize = Math.max(...measured.map((sample) => sample.fontSize));
      let worst: { sample: TextSample; minimum: number; margin: number } | null = null;
      for (const sample of measured) {
        if (sample.alpha < SETTLED_FRACTION * maxAlpha || sample.fontSize < SETTLED_FRACTION * maxSize) continue;
        const minimum = contrastMinimum(sample.fontSize, sample.fontWeight);
        const margin = sample.contrast! - minimum;
        if (!worst || margin < worst.margin) worst = { sample, minimum, margin };
      }
      if (!worst || worst.margin >= CONTRAST_WARNING_BAND) continue;
      const ratio = round2(worst.sample.contrast!);
      const large = worst.minimum === 3;
      const error = worst.margin < 0;
      found.push({
        margin: worst.margin,
        issue: {
          severity: error ? 'error' : 'warning',
          code: error ? LintCodes.contrastLow : LintCodes.contrastNear,
          path: record.path,
          frame: worst.sample.frame,
          message: error
            ? `Contraste do texto ${record.label} de ${ratio}:1 sobre o fundo renderizado; o mínimo para texto ${large ? 'grande' : 'normal'} é ${worst.minimum}:1.`
            : `Contraste do texto ${record.label} de ${ratio}:1, perto do mínimo de ${worst.minimum}:1 para texto ${large ? 'grande' : 'normal'}.`,
          expected: `≥ ${worst.minimum}:1` + (error ? '' : ` (aviso abaixo de ${worst.minimum + CONTRAST_WARNING_BAND}:1)`),
          actual: `${ratio}:1 (90% do fundo atrás do texto)`,
          hint: 'Clareie ou escureça a cor do texto ou do fundo. Texto grande é ≥ 66 px, ou ≥ 52 px com peso 700.',
        },
      });
    }
    return found.sort((a, b) => a.margin - b.margin).map((item) => item.issue);
  }
}

/**
 * True when placement `index` is an entrance overshoot (see ENTRANCE_WINDOW_FRAMES):
 * near the first visible sample and followed, soon after, by a sample of the
 * same text drawn clearly smaller. `placements` are in frame order.
 */
export function isEntranceOvershoot(placements: readonly { frame: number; fontSize: number }[], index: number): boolean {
  const sample = placements[index];
  if (sample.frame - placements[0].frame > ENTRANCE_WINDOW_FRAMES) return false;
  return placements.some(
    (later, j) => j > index && later.frame - sample.frame <= ENTRANCE_SETTLE_FRAMES && later.fontSize * (1 + SCALE_TOLERANCE) < sample.fontSize,
  );
}

/** Worst minimum and conservative overrun of a text over the samples where neither an entrance nor a passage explains it. */
function settleSafeAreas(record: TextRecord, conservative: Margins, { minimum, frame }: LintRuler): void {
  const placements = [...record.placements].sort((a, b) => a.frame - b.frame);
  record.minimum = null;
  record.conservative = null;
  const refused = placements.filter((placement, index) => {
    if (placement.minimum === 0 && placement.conservative === 0) return false;
    if (isEntranceOvershoot(placements, index)) return false;
    const margins = placement.minimum > 0 ? minimum : conservative;
    return !(record.motion && isPassage(record.motion, placements, placement.frame, margins, SAFE_AREA_TOLERANCE, frame));
  });
  const { motion, movesPath } = record;
  // A text that also stops out there needs another place, not another duration.
  const passing = movesPath !== null && motion !== null && refused.every((placement) => !isAtRest(motion, placement.frame));
  for (const placement of refused) {
    const marks = {
      ...(placement.sideways ? { sideways: true } : {}),
      ...(passing ? { passing } : {}),
    };
    if (placement.minimum > 0) record.minimum = keep(record.minimum, placement.minimum, placement.frame, placement.detail, marks);
    else record.conservative = keep(record.conservative, placement.conservative, placement.frame, placement.detail, marks);
  }
}

/** Stable order: errors first, then code, path and frame. */
export function sortIssues(issues: readonly LintIssue[]): LintIssue[] {
  const rank = (issue: LintIssue) => (issue.severity === 'error' ? 0 : 1);
  const text = (x: string, y: string) => (x < y ? -1 : x > y ? 1 : 0);
  // Ordinal string comparison: the order must not depend on the machine's locale.
  return [...issues].sort((a, b) => rank(a) - rank(b) || text(a.code, b.code) || text(a.path, b.path) || a.frame - b.frame);
}
