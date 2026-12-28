/**
 * Two texts mixed by a dissolve (docs/index.html#animacao-lint). `fade` and `zoom` add the two scenes, so a text of the
 * one that leaves and another text of the one that enters, in the same place, are drawn over each other and neither is
 * read. The renderer measures nothing during a transition, but both sides are known: the scene that leaves stays on its
 * last frame, and the one that enters is measured on its first frame alone. The captions are the exception: none of them is
 * drawn in the scene that leaves (`useSceneHeld` in elements/text/caption), so on that side they mix with nothing.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { textPath, VISIBLE_ALPHA } from './analyze.ts';
import { intersect, isEmptyRect } from './math.ts';
import { LintCodes, type LintIssue, type MeasuredText, type Rect } from './types.ts';

/** Share of the smaller line under the other one from which the letters mix; line boxes of neighbors touch by less. */
export const MIXED_SHARE = 0.2;

const area = (box: Rect) => (isEmptyRect(box) ? 0 : (box.right - box.left) * (box.bottom - box.top));

/** Largest share of a line of one text covered by a line of the other, of the smaller of the two. */
function sharedPart(a: MeasuredText, b: MeasuredText): number {
  return Math.max(0, ...a.lines.flatMap((one) => b.lines.map((other) => area(intersect(one, other)) / Math.max(1, Math.min(area(one), area(other))))));
}

const reads = (text: MeasuredText) => text.role !== 'decorative' && text.text !== '' && text.opacity * text.color[3] >= VISIBLE_ALPHA;

export class TransitionTextsLint {
  /** Scenes that enter dissolving, by the last frame of the scene before and by their own first frame alone. */
  private readonly leaving = new Map<number, number>();
  private readonly alone = new Map<number, number>();
  private readonly left = new Map<number, MeasuredText[]>();
  private readonly entered = new Map<number, MeasuredText[]>();
  private readonly composition: ResolvedComposition;

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
    composition.scenes.forEach(({ transition, startFrame }, i) => {
      if (i === 0 || (transition.kind !== 'fade' && transition.kind !== 'zoom')) return;
      this.leaving.set(startFrame - 1, i);
      this.alone.set(startFrame + transition.durationFrames, i);
    });
  }

  add(frame: number, texts: readonly MeasuredText[]): void {
    const after = this.leaving.get(frame);
    if (after !== undefined) this.left.set(after, texts.filter((text) => text.scene === after - 1 && text.role !== 'caption' && reads(text)));
    const own = this.alone.get(frame);
    if (own !== undefined) this.entered.set(own, texts.filter((text) => text.scene === own && reads(text)));
  }

  /** One warning per transition, about the two texts that mix the most. */
  issues(): LintIssue[] {
    return [...this.alone.values()].flatMap((i): LintIssue[] => {
      const { startFrame, transition } = this.composition.scenes[i];
      const pairs = (this.left.get(i) ?? []).flatMap((before) => (this.entered.get(i) ?? [])
        // The same text in both scenes is one text that stays.
        .filter((after) => after.text !== before.text)
        .map((after) => ({ before, after, share: sharedPart(before, after) })));
      const worst = pairs.reduce((most, pair) => (pair.share > most.share ? pair : most), { share: 0 } as (typeof pairs)[number]);
      if (!(worst.share >= MIXED_SHARE)) return [];
      return [{
        severity: 'warning',
        code: LintCodes.transitionTextsMixed,
        path: textPath(worst.after),
        frame: startFrame,
        message: `A transição ${transition.kind} mistura o texto «${worst.before.text}», que sai, com «${worst.after.text}», que entra no mesmo lugar.`,
        expected: 'textos em lugares diferentes, ou só um deles durante a transição',
        actual: `${Math.round(worst.share * 100)}% de uma linha sobre a outra`,
        hint: 'Mude o y de um dos textos, faça o que sai terminar ou o que entra começar fora da transição, ou use wipe, push ou slide, que não somam as duas cenas.',
      }];
    });
  }
}
