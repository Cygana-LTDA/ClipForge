/**
 * What goes wrong in one copy of a motion.pattern and not in the drawing alone (docs/index.html#animacao-lint): another copy
 * over its text, and a place where nobody sees it. Warnings: a full background may want both. Light that flashes needs
 * nothing here: the motion pass looks at the whole frame, so it already sees the copies together.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { propsPath } from './analyze.ts';
import { LintCodes, type LintIssue, type MeasuredCopy } from './types.ts';

/** Share of the letters under other copies from which the word is lost: one letter in four. */
export const COVERED_TEXT_SHARE = 0.25;

interface Copy {
  frame: number;
  inside: boolean;
  covered: { frame: number; text: string; share: number } | null;
}

export class PatternLint {
  private readonly composition: ResolvedComposition;
  /** By pattern, then by copy. */
  private readonly patterns = new Map<string, Map<number, Copy>>();

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
  }

  add(frame: number, copies: readonly MeasuredCopy[] = []): void {
    for (const { scene, layer, index, inside, covered } of copies) {
      const path = propsPath(scene, layer) + '/rule';
      const list = this.patterns.get(path) ?? new Map<number, Copy>();
      this.patterns.set(path, list);
      const known = list.get(index) ?? { frame, inside: false, covered: null };
      list.set(index, {
        frame: known.frame,
        inside: known.inside || inside,
        covered: covered && covered.share > (known.covered?.share ?? 0) ? { frame, ...covered } : known.covered,
      });
    }
  }

  issues(): LintIssue[] {
    const { width, height } = this.composition;
    return [...this.patterns].flatMap(([path, list]): LintIssue[] => {
      const copies = [...list].sort(([a], [b]) => a - b);
      const covered = copies.flatMap(([index, { covered: found }]) => (found && found.share >= COVERED_TEXT_SHARE ? [{ index, ...found }] : [])).sort((a, b) => b.share - a.share);
      const lost = copies.filter(([, { inside }]) => !inside);
      const [worst] = covered;
      return [
        ...(worst ? [{
          severity: 'warning' as const,
          code: LintCodes.patternTextCovered,
          path,
          frame: worst.frame,
          message: `Outra cópia cobre o texto «${worst.text}» da cópia ${worst.index}.`,
          expected: `até ${COVERED_TEXT_SHARE * 100}% do texto coberto`,
          actual: `${Math.round(worst.share * 100)}% na cópia ${worst.index}${covered.length > 1 ? `; ${covered.length} cópias com texto coberto` : ''}`,
          hint: 'Afaste as cópias, diminua o desenho, ou use except para mover ou esconder a que atrapalha.',
        }] : []),
        ...(lost.length > 0 ? [{
          severity: 'warning' as const,
          code: LintCodes.patternCopyOffScreen,
          path,
          frame: lost[0][1].frame,
          message: `${lost.length === 1 ? `A cópia ${lost[0][0]} fica` : `${lost.length} cópias ficam`} o tempo todo fora da tela.`,
          expected: `alguma parte dentro de ${width} × ${height}`,
          actual: `${lost.length === 1 ? 'cópia' : 'cópias'} ${lost.slice(0, 8).map(([index]) => index).join(', ')}${lost.length > 8 ? '…' : ''}`,
          hint: 'Diminua count ou traga place para dentro da tela.',
        }] : []),
      ];
    });
  }
}
