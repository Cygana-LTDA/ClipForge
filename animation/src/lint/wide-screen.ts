/**
 * What goes wrong only on the horizontal screen (docs/index.html#animacao-lint): an upright photo that fills a lying box and
 * shows a strip of itself, and two country names that touch in data.scale-compare. Both are warnings: the piece may want them.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { union } from './math.ts';
import { LintCodes, type LintIssue, type MeasuredText, type Rect } from './types.ts';

/** A picture of the frame drawn now: the layer it belongs to and its own size, before any crop. */
export interface MeasuredPicture {
  layer: string;
  width: number;
  height: number;
}

/** Evaluated by the renderer in the page after each seek. The size of the file is known only there. */
export const PICTURES_EXPRESSION = `[...document.querySelectorAll('[data-cf-layer] img')].map((img) => ({
  layer: img.closest('[data-cf-layer]').getAttribute('data-cf-layer'), width: img.naturalWidth, height: img.naturalHeight,
}))`;

/** Below this share, more of the photo is out than in. A 9:16 photo in 16:9 shows 32%, a 4:5 one 45%, a square one 56%. */
export const PICTURE_MIN_SHARE = 0.5;

/** Two names closer than this read as one: it is about the space between two words in the size they are drawn (44 px). */
export const LABEL_MIN_GAP_PX = 12;

const WHOLE = 'Para a foto inteira, use fit "whole"';
/** The elements with `fit`, `width`, `height` and `focusY`, and the way out each one offers. */
const PICTURE_WAYS_OUT: Record<string, string> = {
  'media.image': WHOLE,
  'media.video': WHOLE.replace('a foto inteira', 'o vídeo inteiro'),
  'media.ken-burns': `${WHOLE}, ou "travel" para percorrê-la de cima a baixo`,
};

export class WideScreenLint {
  private readonly composition: ResolvedComposition;
  private readonly pictures = new Map<string, LintIssue>();
  private readonly labels = new Map<string, { gap: number; issue: LintIssue }>();

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
  }

  add(frame: number, texts: readonly MeasuredText[], pictures: readonly MeasuredPicture[]): void {
    if (this.composition.width <= this.composition.height) return;
    for (const picture of pictures) this.addPicture(frame, picture);
    this.addLabels(frame, texts);
  }

  issues(): LintIssue[] {
    return [...this.pictures.values(), ...[...this.labels.values()].map(({ issue }) => issue)];
  }

  private addPicture(frame: number, { layer: id, width, height }: MeasuredPicture): void {
    if (height <= width || width <= 0) return;
    const i = this.composition.scenes.findIndex((scene) => scene.startFrame <= frame && frame < scene.endFrame);
    const scene = this.composition.scenes[i];
    if (scene?.kind !== 'layers') return;
    const j = scene.layers.findIndex((layer) => layer.id === id);
    const { element, props } = scene.layers[j] ?? {};
    const wayOut = element && PICTURE_WAYS_OUT[element.id];
    // Another focusY says which strip the author wants: the crop was chosen.
    if (!wayOut || props?.fit !== 'cover' || props.focusY !== 50) return;
    const share = (width / height) / (Number(props.width) / Number(props.height));
    const path = `/scenes/${i}/layers/${j}/props/fit`;
    if (share >= PICTURE_MIN_SHARE || this.pictures.has(path)) return;
    const what = element.id === 'media.video' ? 'O vídeo em pé' : 'A foto em pé';
    this.pictures.set(path, {
      severity: 'warning',
      code: LintCodes.pictureCropped,
      path,
      frame,
      message: `${what} enche uma caixa deitada, e só ${Math.round(share * 100)}% da altura aparece.`,
      expected: `${PICTURE_MIN_SHARE * 100}% ou mais`,
      actual: `${Math.round(share * 100)}%`,
      hint: `${wayOut}. Para outro recorte, mude focusY (0 é o topo, 100 a base) ou use uma caixa mais estreita.`,
    });
  }

  private addLabels(frame: number, texts: readonly MeasuredText[]): void {
    const names = texts.flatMap((text) => {
      const scene = this.composition.scenes[text.scene];
      const layer = scene?.kind === 'layers' && text.layer !== null ? scene.layers[text.layer] : undefined;
      const box = layer?.element.id === 'data.scale-compare' && text.prop !== null ? union(text.lines) : null;
      return box ? [{ ...text, box, path: `/scenes/${text.scene}/layers/${text.layer}/props` }] : [];
    });
    names.forEach((a, k) => {
      for (const b of names.slice(k + 1)) {
        if (a.path !== b.path || !besides(a.box, b.box)) continue;
        const gap = Math.round(Math.max(a.box.left, b.box.left) - Math.min(a.box.right, b.box.right));
        // The wider name is the one to shorten.
        const [long, other] = a.box.right - a.box.left >= b.box.right - b.box.left ? [a, b] : [b, a];
        const path = `${long.path}${long.prop}`;
        if (gap >= LABEL_MIN_GAP_PX || gap >= (this.labels.get(path)?.gap ?? Infinity)) continue;
        this.labels.set(path, {
          gap,
          issue: {
            severity: 'warning',
            code: LintCodes.textTouching,
            path,
            frame,
            message: gap < 0 ? `O nome «${long.text}» passa por cima de «${other.text}».` : `O nome «${long.text}» quase encosta em «${other.text}».`,
            expected: `${LABEL_MIN_GAP_PX} px ou mais entre os dois`,
            actual: `${gap} px`,
            hint: 'Encurte o nome, ou compare menos países, para sobrar mais largura para cada um.',
          },
        });
      }
    });
  }
}

/** The two boxes share a height, so what separates them is only the space from side to side. */
const besides = (a: Rect, b: Rect) => Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top);
