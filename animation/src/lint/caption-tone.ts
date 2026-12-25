/**
 * A caption that changes from the problem to the solution pill in the middle of a sentence (docs/index.html#animacao-lint).
 * The tone is a phase of the story, so the change reads as a mistake when the sentence is still going. Where to change is
 * the author's: this only warns, and says nothing about a transcript without punctuation, where no sentence ends.
 *
 * Also the colors of a keyword in the pill, read from the document: the pill is on screen for the length of a word, and
 * the sampled frames of the pixel contrast rule may miss it.
 */
import { findBrand } from '../brand/index.ts';
import type { ResolvedComposition, ResolvedWord } from '../composition/types.ts';
import { wordsInWindow } from '../elements/text/caption/chunks.ts';
import { CAPTION_MODE_STYLE, KEYWORD_BRAND_COLOR, KEYWORD_DEFAULT_COLOR, WIDE_CAPTION_SIZE } from '../elements/text/caption/layout.ts';
import { contrastMinimum, contrastRatio, relativeLuminance } from './math.ts';
import { LintCodes, type LintIssue } from './types.ts';

const SENTENCE_END = /[.?!…]["”»)\]]*$/u;

export function captionToneIssues(composition: ResolvedComposition): LintIssue[] {
  return [...toneIssues(composition), ...keywordContrastIssues(composition)];
}

/** `lint.caption.keyword_contrast`: letters against the pill of a keyword, by the same minimum as the pixel rule. */
function keywordContrastIssues(composition: ResolvedComposition): LintIssue[] {
  const colors = findBrand(composition.brand)?.colors as Record<string, string> | undefined;
  const light = (value: unknown) => {
    const hex = typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value) ? value : colors?.[String(value)];
    if (!hex) return undefined;
    const [r, g, b] = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
    return relativeLuminance(r, g, b);
  };
  const wide = composition.width > composition.height;
  return composition.scenes.flatMap((scene, i) => (scene.kind !== 'layers' ? [] : scene.layers.flatMap((layer, j): LintIssue[] => {
    const { mode, tone, keywords, color, keywordColor, keywordTextColor, size } = layer.props;
    if (layer.element.id !== 'text.caption' || mode !== 'pill' || tone !== undefined || !Array.isArray(keywords) || keywords.length === 0) return [];
    const letters = light(keywordTextColor ?? color);
    const pill = light(keywordColor ?? (layer.element.version >= 5 ? KEYWORD_BRAND_COLOR : KEYWORD_DEFAULT_COLOR).pill);
    if (letters === undefined || pill === undefined) return [];
    const ratio = contrastRatio(letters, pill);
    const minimum = contrastMinimum(Number(size ?? (wide ? WIDE_CAPTION_SIZE.pill : CAPTION_MODE_STYLE.pill.size)), CAPTION_MODE_STYLE.pill.weight);
    if (ratio >= minimum) return [];
    const chosen = layer.element.version >= 6 ? 'keywordTextColor' : 'keywordColor';
    return [{
      severity: 'warning' as const,
      code: LintCodes.captionKeywordContrast,
      path: `/scenes/${i}/layers/${j}/props/${chosen}`,
      frame: scene.startFrame + layer.startFrame,
      message: `A palavra-chave da legenda fica com ${ratio.toFixed(1)}:1 dentro do destaque, e o mínimo é ${minimum}:1.`,
      expected: `≥ ${minimum}:1`,
      actual: `${ratio.toFixed(1)}:1`,
      hint: layer.element.version >= 6 ? 'Escolha em keywordTextColor uma cor que contraste com o destaque, ou mude keywordColor.' : 'Use um destaque que contraste com a letra, ou text.caption v6 e escolha keywordTextColor.',
    }];
  })));
}

function toneIssues(composition: ResolvedComposition): LintIssue[] {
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
