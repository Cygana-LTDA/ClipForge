/**
 * A caption that changes from the problem to the solution pill in the middle of a sentence (docs/index.html#animacao-lint).
 * The tone is a phase of the story, so the change reads as a mistake when the sentence is still going. Where to change is
 * the author's: this only warns, and says nothing about a transcript without punctuation, where no sentence ends.
 */
import type { ResolvedComposition, ResolvedWord } from '../composition/types.ts';
import { wordsInWindow } from '../elements/text/caption/chunks.ts';
import { LintCodes, type LintIssue } from './types.ts';

const SENTENCE_END = /[.?!…]["”»)\]]*$/u;

export function captionToneIssues(composition: ResolvedComposition): LintIssue[] {
  const words = composition.words ?? [];
  if (!words.some((word) => SENTENCE_END.test(word.text))) return [];
  const spoken: { path: string; tone: string; first: ResolvedWord; last: ResolvedWord }[] = [];
  composition.scenes.forEach((scene, i) => {
    if (scene.kind !== 'layers') return;
    scene.layers.forEach((layer, j) => {
      const { tone, mode } = layer.props;
      if (layer.element.id !== 'text.caption' || mode !== 'pill' || typeof tone !== 'string') return;
      const said = wordsInWindow(words, scene.startFrame + layer.startFrame, scene.startFrame + Math.min(layer.endFrame, scene.durationFrames));
      if (said.length > 0) spoken.push({ path: `/scenes/${i}/layers/${j}/props/tone`, tone, first: said[0], last: said[said.length - 1] });
    });
  });
  spoken.sort((a, b) => a.first.startFrame - b.first.startFrame || a.first.index - b.first.index);
  return spoken.slice(1).flatMap((next, k) => {
    const before = spoken[k];
    if (next.tone === before.tone || next.first.index <= before.last.index) return [];
    // Words said between the two captions, without one, may end the sentence too.
    if (words.some((word) => word.index >= before.last.index && word.index < next.first.index && SENTENCE_END.test(word.text))) return [];
    return [{
      severity: 'warning' as const,
      code: LintCodes.captionToneMidSentence,
      path: next.path,
      frame: next.first.startFrame,
      message: `A legenda troca de tom no meio da frase, entre "${before.last.text}" e "${next.first.text}".`,
      expected: 'troca entre duas frases',
      actual: `de ${before.tone} para ${next.tone} na palavra ${next.first.index}`,
      hint: 'Aviso: se não for de propósito, passe o corte entre as duas camadas de legenda para o fim da frase.',
    }];
  });
}
