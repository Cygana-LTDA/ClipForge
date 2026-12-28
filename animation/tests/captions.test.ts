// F4 (docs/index.html#animacao-legendas and #animacao-catalogo): caption chunking, the tech elements'
// pure logic, the tech-stage template and the narration-fit rule, plus static
// renders of the two narrated examples through the bare <Composition>.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition, ResolvedWord } from '../src/composition/types.ts';
import { wordFrames } from '../src/composition/types.ts';
import {
  activeChunk,
  CAPTION_MIN_FRAMES,
  CAPTION_MODES,
  captionChunks,
  captionRules,
  type CaptionSense,
  chunkRules,
  displayWord,
  endsClause,
  groupWords,
  mergeShortGroups,
  mergeSimultaneousGroups,
  wordAnchor,
  wordsInWindow,
} from '../src/elements/text/caption/chunks.ts';
import { BRAND_CAPTION, brandCaptionLines, CAPTION_BAND, captionColors, CAPTION_MODE_STYLE, CAPTION_WIDTH, PUNCH_EM_PER_CHAR, punchFontSize, WIDE_CAPTION, wideCaptionLines, WINDOW_CAPTION, windowCaptionLines } from '../src/elements/text/caption/layout.ts';
import { brands } from '../src/brand/index.ts';
import { AD_FREE_AREA, CAPTION_LIMIT_Y, CONSERVATIVE_LIMIT_Y, contrastRatio, relativeLuminance } from '../src/lint/math.ts';
import { SELECTION_HANDLE, selectionGeometry, selectionReveal } from '../src/elements/text/selection-box/geometry.ts';
import { chipEntrance, chipText, chipTranslateX } from '../src/elements/label/chip/chip.ts';
import { leaderProgress, leaderSide, leaderTextPlacement } from '../src/elements/label/leader-line/geometry.ts';
import { deviceEntrance, deviceGeometry, screenTextColor } from '../src/elements/ui/device-mock/geometry.ts';
import { activePose, bobOffset, isBlinking, mascotBox, posePop } from '../src/elements/ui/reaction-mascot/pose.ts';
import { cellValue, highlightState, rowReveal, tableLayout, TABLE_LEFT, TABLE_WIDTH } from '../src/elements/ui/spec-table/layout.ts';
import { DEVICE_BASELINE, deviceCenters, deviceWidths, LABEL_LINE_BOTTOM, LABEL_SIZE } from '../src/templates/tech-stage/layout.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { NARRATION_CUT_TOLERANCE_FRAMES, validateDocument, type ValidationContext } from '../src/validate/document.ts';
import { importTsx } from './helpers/bundle.ts';
import { fixturesRoot, loadContext, packageRoot } from './helpers/fixtures.ts';

const transcript = JSON.parse(readFileSync(join(fixturesRoot, 'transcripts', 'narration-short.snapshot.json'), 'utf8')) as {
  words: { index: number; text: string; startSeconds: number; endSeconds: number }[];
};
const WORDS: ResolvedWord[] = transcript.words.map((w) => ({ index: w.index, text: w.text, ...wordFrames(w.startSeconds, w.endSeconds) }));
const texts = (words: readonly ResolvedWord[]) => words.map((w) => w.text).join(' ');

function word(index: number, text: string, startFrame: number, endFrame: number): ResolvedWord {
  return { index, text, startFrame, endFrame };
}

describe('caption: membership by anchor frame', () => {
  test('anchor is the middle frame of [start, end)', () => {
    assert.equal(wordAnchor(word(0, 'a', 10, 11)), 10);
    assert.equal(wordAnchor(word(0, 'a', 72, 101)), 86);
    assert.equal(wordAnchor(word(0, 'a', 10, 14)), 11);
  });

  test('a word grazing a cut belongs to the scene holding most of it', () => {
    // Word 9 "respirar." is frames 72–101; a cut at 98 leaves 3 frames after it.
    assert.deepEqual(wordsInWindow(WORDS, 45, 98).map((w) => w.index), [5, 6, 7, 8, 9]);
    assert.deepEqual(wordsInWindow(WORDS, 98, 250).map((w) => w.index), [10, 11, 12, 13, 14, 15, 16, 17, 18]);
    // Every word is in exactly one of two adjacent windows.
    for (const cut of [20, 45, 73, 101, 160]) {
      const left = wordsInWindow(WORDS, 0, cut).length;
      const right = wordsInWindow(WORDS, cut, 270).length;
      assert.equal(left + right, WORDS.length);
    }
  });
});

describe('caption: chunking', () => {
  test('clause punctuation ends a chunk (quotes and brackets after it too)', () => {
    for (const t of ['som,', 'respirar.', 'sol.', 'é?', 'sim!', 'fim."', 'isso…', 'a;', '(nota).']) assert.ok(endsClause(t), t);
    for (const t of ['oceano', 'R$', '3,4', 'e-mail']) assert.ok(!endsClause(t), t);
  });

  test('punch: one word per change, very short words paired so no change is under 0.3 s', () => {
    const chunks = captionChunks(WORDS, 0, 270, chunkRules('punch'));
    assert.deepEqual(chunks.map((c) => texts(c.words)), [
      'Se o',
      'oceano',
      'tivesse som,',
      'você ouviria',
      'o mar',
      'respirar.',
      'Cada',
      'onda',
      'carrega',
      'o',
      'calor do',
      'sol.',
      'Escute',
      'atentamente.',
    ]);
    for (const c of chunks) assert.ok(c.words.length <= 2);
  });

  test('progressive: up to 4 words, broken by punctuation, pauses and the 0.8 s span', () => {
    const chunks = captionChunks(WORDS, 0, 270, chunkRules('progressive'));
    assert.deepEqual(chunks.map((c) => texts(c.words)), [
      'Se o oceano',
      'tivesse som,',
      'você ouviria o mar',
      'respirar.',
      'Cada onda',
      'carrega',
      'o calor do',
      'sol.',
      'Escute',
      'atentamente.',
    ]);
  });

  test('pill and minimal follow their word limits', () => {
    for (const c of captionChunks(WORDS, 0, 270, chunkRules('pill'))) assert.ok(c.words.length <= 5);
    for (const c of captionChunks(WORDS, 0, 270, chunkRules('minimal'))) assert.ok(c.words.length <= 2);
    assert.equal(chunkRules('progressive', 2).maxWords, 2);
  });

  test('every change lasts 0.3 s or more, and at most ~1 s past the speech', () => {
    for (const mode of CAPTION_MODES) {
      const chunks = captionChunks(WORDS, 0, 270, chunkRules(mode));
      for (const c of chunks) {
        const shown = c.showUntil - c.showFrom;
        assert.ok(shown >= CAPTION_MIN_FRAMES, `${mode}: "${texts(c.words)}" ${shown} quadros`);
        // A single word longer than the span limit is the only way past 1 s (+ hold).
        const speech = c.words[c.words.length - 1].endFrame - c.words[0].startFrame;
        assert.ok(shown <= Math.max(30, speech + 6) + 1, `${mode}: "${texts(c.words)}" ${shown} quadros`);
      }
    }
  });

  test('chunks start on the first frame of their first word (transcript timing is never moved)', () => {
    for (const mode of CAPTION_MODES) {
      for (const c of captionChunks(WORDS, 0, 270, chunkRules(mode))) assert.equal(c.showFrom, c.words[0].startFrame);
    }
  });

  test('chunks never overlap, silence clears the screen, short blanks are closed', () => {
    const chunks = captionChunks(WORDS, 0, 270, chunkRules('progressive'));
    for (let i = 1; i < chunks.length; i++) assert.ok(chunks[i - 1].showUntil <= chunks[i].showFrom);
    // "respirar." ends at 101; the next word starts at 117: blank from 107.
    assert.equal(activeChunk(chunks, 106)?.words[0].text, 'respirar.');
    assert.equal(activeChunk(chunks, 110), null);
    assert.equal(activeChunk(chunks, 117)?.words[0].text, 'Cada');
  });

  test('the window clips the last chunk and drops words outside it', () => {
    const chunks = captionChunks(WORDS, 45, 101, chunkRules('progressive'));
    assert.deepEqual(chunks.map((c) => texts(c.words)), ['você ouviria o mar', 'respirar.']);
    assert.equal(chunks[chunks.length - 1].showUntil, 101);
    assert.deepEqual(captionChunks([], 0, 90, chunkRules('punch')), []);
  });

  test('merge stops at a clause break and at the merge limit', () => {
    const rules = chunkRules('punch');
    const fast = [word(0, 'a', 0, 3), word(1, 'b', 3, 6), word(2, 'c', 6, 9), word(3, 'd', 9, 30)];
    const merged = mergeShortGroups(groupWords(fast, rules), rules);
    assert.ok(merged.every((g) => g.length <= 2));
    const clause = [word(0, 'a.', 0, 3), word(1, 'b', 3, 30)];
    assert.deepEqual(mergeShortGroups(groupWords(clause, rules), rules).map((g) => g.length), [1, 1]);
  });

  test('display text: edge punctuation dropped, case by mode', () => {
    assert.equal(displayWord('som,', 'punch', 'auto'), 'SOM');
    assert.equal(displayWord('respirar.', 'progressive', 'auto'), 'respirar');
    assert.equal(displayWord('Escute', 'minimal', 'auto'), 'escute');
    assert.equal(displayWord('é?', 'pill', 'auto'), 'é?');
    assert.equal(displayWord('Cada', 'punch', 'none'), 'Cada');
  });

  test('punch size shrinks to fit the caption width', () => {
    assert.equal(punchFontSize('SOM', 124), 124);
    const long = 'ATENTAMENTE';
    const size = punchFontSize(long, 124);
    assert.ok(size < 124 && long.length * PUNCH_EM_PER_CHAR * size <= CAPTION_WIDTH);
    assert.equal(punchFontSize('X'.repeat(60), 124), 56);
  });

  test('default bottom captions stay inside the caption conservative area (y 1460)', () => {
    for (const mode of ['punch', 'pill', 'minimal'] as const) {
      const s = CAPTION_MODE_STYLE[mode];
      assert.ok(s.y + (s.size * 1.25) / 2 <= CAPTION_LIMIT_Y, mode);
    }
  });
});

describe('caption blocks that close a thought (text.caption v3)', () => {
  /** Evenly spoken words; `/` before a word is a pause of 20 frames, `~` one of 8. */
  const say = (line: string): ResolvedWord[] => {
    let frame = 0;
    return line.split(' ').map((part, index) => {
      if (part.startsWith('/')) frame += 20;
      if (part.startsWith('~')) frame += 8;
      const text = part.replace(/^[/~]/, '');
      const length = Math.max(3, Math.round(text.length * 1.9));
      frame += length;
      return word(index, text, frame - length, frame);
    });
  };
  const pill = { mode: 'pill', tone: 'problem' } as const;
  const blocks = (words: readonly ResolvedWord[], caption: Parameters<typeof captionRules>[0] = pill, sense: CaptionSense = 'v3') =>
    captionChunks(words, 0, 9999, captionRules(caption, sense)).map((chunk) => texts(chunk.words));

  test('the narration of the support desk: v2 leaves connectives hanging, v3 does not', () => {
    const { transcript: desk } = JSON.parse(readFileSync(join(packageRoot, 'examples', 'transcripts', 'support-desk.json'), 'utf8')) as { transcript: typeof transcript };
    const words = desk.words.map((w) => ({ index: w.index, text: w.text, ...wordFrames(w.startSeconds, w.endSeconds) }));
    assert.deepEqual(blocks(words, pill, false).slice(0, 8), ['Ter uma', 'cópia não', 'basta.', 'Conecte o', 'HD,', 'escolha um', 'arquivo e', 'abra.']);
    assert.deepEqual(blocks(words), ['Ter uma cópia', 'não basta.', 'Conecte o HD,', 'escolha um arquivo', 'e abra.', 'Abriu?', 'Agora sim,', 'é backup.']);
  });

  test('Portuguese and English, at every size of block', () => {
    const pt = say('Quando o computador da recepção trava no meio do atendimento, o cliente espera e a equipe perde tempo com uma solução que não resolve o problema.');
    assert.deepEqual(blocks(pt), ['Quando o computador', 'da recepção', 'trava no meio', 'do atendimento,', 'o cliente espera', 'e a equipe', 'perde tempo', 'com uma solução', 'que não resolve', 'o problema.']);
    const en = say('The backup of the server fails and nobody knows until the day that you need it.');
    const connective = /^(o|a|os|as|um|uma|de|do|da|no|na|com|e|que|the|of|and|until|that|an?)$/i;
    for (const words of [pt, en]) {
      for (const caption of [pill, { mode: 'phrase' }, { mode: 'window' }, { mode: 'progressive' }, { mode: 'minimal' }] as const) {
        const chunks = blocks(words, caption);
        assert.equal(chunks.join(' '), texts(words));
        for (const chunk of chunks) assert.doesNotMatch(chunk.split(' ').pop()!, connective, `${caption.mode}: ${chunks.join(' | ')}`);
      }
    }
  });

  test('a pause cuts, but not between a connective and its word; punctuation always cuts', () => {
    assert.deepEqual(blocks(say('eles /abrem tudo')), ['eles', 'abrem tudo']);
    assert.deepEqual(blocks(say('abra o /arquivo')), ['abra o arquivo']);
    assert.deepEqual(blocks(say('sim, o arquivo abriu')), ['sim,', 'o arquivo abriu']);
  });

  test('limits: words, line and time hold in every mode, and no word is lost or retimed', () => {
    const long = say('a responsabilidade administrativa da confidencialidade e o extraordinariamente complicado desenvolvimento de uma infraestrutura');
    for (const caption of [pill, { mode: 'phrase' }, { mode: 'punch' }, { ...pill, maxWords: 1 }] as const) {
      const rules = captionRules(caption, 'v3');
      const chunks = captionChunks(long, 0, 9999, rules);
      assert.equal(chunks.map((chunk) => texts(chunk.words)).join(' '), texts(long));
      for (const { words, showFrom } of chunks) {
        assert.equal(showFrom, words[0].startFrame);
        // Alone it would be on screen under 0.3 s: rule 3 joins it to the next whatever the limits.
        if (words.length === 1 || words[1].startFrame - words[0].startFrame < CAPTION_MIN_FRAMES) continue;
        assert.ok(texts(words).length <= rules.maxChars && words[words.length - 1].endFrame - words[0].startFrame <= 45, texts(words));
        assert.ok(words.length <= rules.maxWords + (rules.maxWords < 3 ? 2 : 1), texts(words));
      }
    }
    assert.deepEqual(blocks([]), []);
  });

  test('v5 cuts English by subject and verb, and pt-BR as v3', () => {
    const two = { ...pill, maxWords: 2 };
    const night = say('we watch the servers all night so you can sleep');
    assert.deepEqual(blocks(night, two).slice(-2), ['night so you', 'can sleep']);
    assert.deepEqual(blocks(night, two, 'v5'), ['we watch', 'the servers', 'all night', 'so you can sleep']);
    assert.deepEqual(blocks(say('it’s the backup you need when files don’t open'), two, 'v5'), ['it’s the backup', 'you need', 'when files', 'don’t open']);
    const pt = say('Quando o computador da recepção trava no meio do atendimento, o cliente espera e a equipe perde tempo com uma solução que não resolve.');
    for (const maxWords of [1, 2, 3, 5]) assert.deepEqual(blocks(pt, { ...pill, maxWords }, 'v5'), blocks(pt, { ...pill, maxWords }));
  });

  test('a block chosen by the author holds exactly its words; the others follow the rules', () => {
    const words = say('ter uma cópia não basta para a sua equipe');
    const two = { ...pill, maxWords: 2 };
    assert.deepEqual(blocks(words, two, 'v5'), ['ter uma cópia', 'não basta', 'para a sua equipe']);
    assert.deepEqual(blocks(words, { ...two, blocks: [{ from: 0, words: 2 }, { from: 2, words: 1 }] }, 'v5'), ['ter uma', 'cópia', 'não basta', 'para a sua equipe']);
    assert.deepEqual(blocks(words, { ...two, blocks: [{ from: 0, words: 5 }] }, 'v5')[0], 'ter uma cópia não basta');
    // Of two that overlap, the later one wins; words out of the window mark nothing.
    assert.deepEqual(blocks(words, { ...two, blocks: [{ from: 0, words: 5 }, { from: 3, words: 2 }, { from: 90, words: 2 }] }, 'v5').slice(0, 2), ['ter uma cópia', 'não basta']);
  });
});

describe('text.caption v7: what is behind, the band, and the words of its own', () => {
  const whole = (props: Parameters<typeof captionRules>[0]) => captionChunks(WORDS, 0, 270, captionRules(props, 'clause'));
  const shown = (props: Parameters<typeof captionRules>[0]) => whole(props).flatMap((chunk) => chunk.words.map((w) => w.index));

  test('fromWord and toWord keep the caption to those words, both included, and nothing else moves', () => {
    const all = whole({ mode: 'pill' });
    assert.deepEqual(shown({ mode: 'pill', fromWord: 5, toWord: 9 }), [5, 6, 7, 8, 9]);
    assert.equal(shown({ mode: 'pill', fromWord: 10 })[0], 10);
    assert.deepEqual(shown({ mode: 'pill', toWord: 4 }), [0, 1, 2, 3, 4]);
    assert.deepEqual(whole({ mode: 'pill', fromWord: 0, toWord: 18 }), all);
    const [first] = whole({ mode: 'pill', fromWord: 5 });
    assert.equal(first.showFrom, WORDS[5].startFrame);
  });

  test('a word the document hides leaves the caption, and the times of the others stay', () => {
    const hidden = WORDS.map((w) => (w.index === 6 ? { ...w, text: '' } : w));
    const chunks = captionChunks(hidden, 0, 270, captionRules({ mode: 'pill' }, 'clause'));
    assert.deepEqual(chunks.flatMap((chunk) => chunk.words.map((w) => w.index)), WORDS.map((w) => w.index).filter((index) => index !== 6));
    for (const word of chunks.flatMap((chunk) => chunk.words)) assert.deepEqual(word, WORDS[word.index]);
  });

  test('without `over` the colors are the ones of v5 and v6; with it, every kit reads over its ground', () => {
    const luminance = (hex: string) => relativeLuminance(...([1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)) as [number, number, number]));
    for (const mode of CAPTION_MODES) {
      assert.deepEqual(captionColors(mode, { color: 'fg' }, 7), captionColors(mode, { color: 'fg' }, 6));
      assert.equal(captionColors(mode, {}, 7).outline, '#000000');
      for (const { id, colors } of brands) {
        for (const [over, ground] of [['light', '#FFFFFF'], ['dark', '#0A0A0A']] as const) {
          const { text, keyword, keywordText } = captionColors(mode, { over }, 7, colors as Record<string, string>);
          assert.ok(contrastRatio(luminance(text), luminance(ground)) >= 4.5, `${id} ${mode} ${over}: letra`);
          if (mode === 'pill') assert.ok(contrastRatio(luminance(keywordText), luminance(keyword)) >= 3, `${id} ${over}: letra na pílula`);
          else if (mode !== 'progressive') assert.ok(contrastRatio(luminance(keyword), luminance(ground)) >= 3, `${id} ${mode} ${over}: destaque`);
        }
      }
    }
    assert.deepEqual(captionColors('punch', { over: 'light', color: '#123456', keywordColor: 'muted' }, 7, { bg: '#0A0A0A', fg: '#FFFFFF' }),
      { text: '#123456', keyword: 'muted', keywordText: '#FFFFFF', outline: '#FFFFFF' });
  });

  test('lying down, the band fits the box of the captions with its words', () => {
    const face = { family: 'Exo 2', weight: 600 };
    const words = ['Quando', 'o', 'computador', 'trava', 'sempre'];
    for (const size of [64, 160, 300]) {
      const { size: drawn, lines } = wideCaptionLines(face, 'pill', words, new Set([2]), size, true);
      assert.ok((lines.length * CAPTION_MODE_STYLE.pill.lineHeight + 2 * CAPTION_BAND.y) * drawn <= WIDE_CAPTION.height);
      assert.ok(drawn <= wideCaptionLines(face, 'pill', words, new Set([2]), size).size);
    }
  });
});

describe('brand caption (text.caption v2)', () => {
  const FACES = [{ family: 'Exo 2', weight: 600 }, { family: 'Urbanist', weight: 700 }];
  const blocks = [['Um', 'parceiro', 'só'], ['responsável', 'pelo', 'atendimento'], ['Você', 'ouviu', 'a', 'equipe'], ['funcionamento', 'extraordinariamente', 'simplificado'], ['MMMMMMMMMM', 'WWWWWWWWWW', 'MMMMMMMMMM']];

  test('the widest line, and the descenders of the last one, stay in the free area of an ad', () => {
    for (const face of FACES) {
      for (const pill of [true, false]) {
        for (const words of blocks) {
          const { size, lines } = brandCaptionLines(face, words, BRAND_CAPTION.size, pill);
          const at = `${face.family} ${words.join(' ')}`;
          const { x, y, width, lineHeight, padding } = BRAND_CAPTION;
          const w = Math.max(...lines.map((line) => line.width)) + (pill ? 2 * padding.x * size : 0);
          const h = size * (lines.length * lineHeight + (pill ? padding.top + padding.bottom : 0));
          assert.ok(lines.length <= 2 && size >= 32, `${at}: ${lines.length} linhas a ${size} px`);
          assert.equal(lines.flatMap((line) => line.words).length, words.length);
          assert.ok(w <= width && x - w / 2 >= AD_FREE_AREA.left && x + w / 2 <= AD_FREE_AREA.right, `${at}: ${w}`);
          // The line box holds the descender (line height 1.2, half of the rest above and half below).
          assert.ok(y - h / 2 >= AD_FREE_AREA.top && y + h / 2 <= AD_FREE_AREA.bottom, `${at}: ${y + h / 2}`);
        }
      }
    }
  });

  test('window: the words stay inside a window that never changes size, in the free area of an ad', () => {
    const { width, height, y, bar, padding, lineHeight } = WINDOW_CAPTION;
    assert.ok(BRAND_CAPTION.x - width / 2 >= AD_FREE_AREA.left && BRAND_CAPTION.x + width / 2 <= AD_FREE_AREA.right);
    assert.ok(y - height / 2 >= AD_FREE_AREA.top && y + height / 2 <= AD_FREE_AREA.bottom);
    for (const face of FACES) {
      for (const words of blocks) {
        const { size, lines } = windowCaptionLines(face, words, WINDOW_CAPTION.size);
        const at = `${face.family} ${words.join(' ')}`;
        assert.ok(size >= 32 && lines.length * size * lineHeight <= height - bar - padding / 2, `${at}: ${lines.length} linhas a ${size} px`);
        assert.ok(lines.every((line) => line.width <= width - 2 * padding), at);
        assert.equal(lines.flatMap((line) => line.words).length, words.length);
      }
    }
  });

  test('a short block keeps the size asked, and a small one asked is kept', () => {
    assert.equal(brandCaptionLines(FACES[0], blocks[0], 64, true).size, 64);
    assert.equal(brandCaptionLines(FACES[0], blocks[1], 30, true).size, 30);
  });

  test('AD_FREE_AREA is the largest free box of the four destinations of zones.py', () => {
    const source = readFileSync(join(packageRoot, '..', 'verticalad', 'scripts', 'comum', 'zones.py'), 'utf8');
    const table = source.slice(source.indexOf('DESTINATIONS = {'), source.indexOf('DEFAULT_DESTINATIONS'));
    const value = (text: string) => text.split('-').map((part) => ({ W: 1080, H: 1920 })[part.trim()] ?? Number(part)).reduce((a, b) => a - b);
    const zones = [...table.matchAll(/: \(([^)]+)\)/g)].map((match) => match[1].split(',').map(value));
    assert.equal(zones.length, 16);
    const { left, right, top, bottom } = AD_FREE_AREA;
    const covered = (x0: number, y0: number, x1: number, y1: number) => zones.some((zone) => x0 < zone[2] && x1 > zone[0] && y0 < zone[3] && y1 > zone[1]);
    assert.ok(!covered(left, top, right, bottom));
    for (const grown of [[left - 1, top, right, bottom], [left, top - 1, right, bottom], [left, top, right + 1, bottom], [left, top, right, bottom + 1]] as const) assert.ok(covered(...grown), String(grown));
  });
});

describe('selection box, chip and leader line', () => {
  test('selection geometry: outline grown by pad, handles centered on the corners', () => {
    const g = selectionGeometry({ left: 100, top: 200, width: 300, height: 80 }, 10);
    assert.deepEqual(g.outline, { left: 90, top: 190, width: 320, height: 100 });
    assert.equal(g.handles.length, 4);
    assert.deepEqual(g.handles[2], { left: 410 - SELECTION_HANDLE / 2, top: 290 - SELECTION_HANDLE / 2, width: SELECTION_HANDLE, height: SELECTION_HANDLE });
  });

  test('selection reveal: hidden before, snaps from 112% to 100%', () => {
    assert.equal(selectionReveal(-1, 6).visible, false);
    assert.equal(selectionReveal(0, 6).scale, 1.12);
    assert.equal(selectionReveal(6, 6).scale, 1);
    assert.equal(selectionReveal(3, 6).opacity, 1);
    assert.deepEqual(selectionReveal(0, 0), { visible: true, scale: 1, opacity: 1 });
  });

  test('chip: uppercase, anchor translate, entrance', () => {
    assert.equal(chipText(' ao vivo '), 'AO VIVO');
    assert.deepEqual(['left', 'center', 'right'].map((a) => chipTranslateX(a as never)), ['0%', '-50%', '-100%']);
    assert.deepEqual(chipEntrance(6, 6), { opacity: 1, dy: 0 });
    assert.deepEqual(chipEntrance(0, 0), { opacity: 1, dy: 0 });
  });

  test('leader line: text beyond the label point, line draws then text fades in', () => {
    assert.equal(leaderSide(100, 100, 200, 50), 'right');
    assert.equal(leaderSide(100, 100, 20, 50), 'left');
    assert.equal(leaderSide(100, 100, 100, 150), 'below');
    assert.equal(leaderSide(100, 100, 100, 50), 'above');
    assert.equal(leaderTextPlacement('left', 300, 400).transform, 'translate(-100%, -50%)');
    assert.deepEqual(leaderProgress(0, 10), { line: 0, text: 0 });
    assert.deepEqual(leaderProgress(12, 10), { line: 1, text: 1 });
    assert.ok(leaderProgress(5, 10).line > 0.5);
  });
});

describe('device mock, mascot and spec table', () => {
  test('device geometry: phone ~9:19.5 with screen inside, laptop lid on a wider base', () => {
    const phone = deviceGeometry('phone', 300);
    assert.equal(phone.height, 615);
    assert.ok(phone.screen.left > 0 && phone.screen.left + phone.screen.width < 300);
    const laptop = deviceGeometry('laptop', 760);
    assert.ok(laptop.base && laptop.base.width === 760 && laptop.body.width < 760);
    assert.equal(laptop.height, laptop.body.height + laptop.base!.height);
    assert.deepEqual(deviceEntrance(12, 12), { opacity: 1, dy: 0 });
  });

  test('placeholder screen text takes the readable color (white on red, black on cyan)', () => {
    assert.equal(screenTextColor('#BE1622'), '#FFFFFF');
    assert.equal(screenTextColor('#00E5FF'), '#0A0A0A');
    assert.equal(screenTextColor('#0A0A0A'), '#FFFFFF');
  });

  test('mascot pose timeline: last change at or before the frame, ties to the later item', () => {
    const poses = [
      { from: 30, pose: 'wow' as const },
      { from: 10, pose: 'happy' as const },
      { from: 30, pose: 'sad' as const },
    ];
    assert.deepEqual(activePose(poses, 0), { pose: 'idle', since: 0 });
    assert.deepEqual(activePose(poses, 10), { pose: 'happy', since: 10 });
    assert.deepEqual(activePose(poses, 45), { pose: 'sad', since: 30 });
    assert.deepEqual(activePose(undefined, 5), { pose: 'idle', since: 0 });
    assert.equal(posePop(0), 1.12);
    assert.equal(posePop(6), 1);
    assert.equal(bobOffset(0), 0);
    assert.equal(isBlinking(0), false);
    assert.equal(isBlinking(51), true);
    assert.deepEqual(mascotBox('bottom-right', 220), { left: 800, top: 1560 });
  });

  test('spec table: columns split the width after the label column; rows staggered; crown after the column', () => {
    const layout = tableLayout(3, 4, 560);
    assert.equal(layout.columns.length, 3);
    const last = layout.columns[2];
    assert.ok(Math.abs(last.left + last.width - (TABLE_LEFT + TABLE_WIDTH)) < 1e-9);
    assert.equal(layout.rowTops.length, 4);
    assert.equal(rowReveal(0, -1).opacity, 0);
    assert.equal(rowReveal(100, 3).opacity, 1);
    assert.deepEqual(highlightState(0, 30), { column: 0, crown: 0 });
    assert.equal(highlightState(38, 30).column, 1);
    assert.equal(highlightState(42, 30).crown, 1);
    assert.equal(cellValue(['a'], 1), '');
  });
});

describe('tech-stage layout', () => {
  test('devices fit the frame side by side, centered on 540', () => {
    for (const kinds of [['phone'], ['laptop'], ['phone', 'phone'], ['phone', 'laptop'], ['laptop', 'laptop']] as const) {
      const widths = deviceWidths(kinds);
      const centers = deviceCenters(widths);
      const left = centers[0] - widths[0] / 2;
      const right = centers[centers.length - 1] + widths[widths.length - 1] / 2;
      assert.ok(left >= 60 && right <= 1020, `${kinds}: ${left}–${right}`);
      assert.ok(Math.abs((left + right) / 2 - 540) < 1e-9);
      // The tallest device stays below the caption block (~440).
      kinds.forEach((kind, i) => assert.ok(DEVICE_BASELINE - deviceGeometry(kind, widths[i]).height >= 450, `${kind} ${widths[i]}`));
    }
  });

  test('device labels end above the conservative bottom margin (y 1380)', () => {
    assert.ok(LABEL_LINE_BOTTOM + 14 + LABEL_SIZE * 1.2 <= CONSERVATIVE_LIMIT_Y);
  });
});

describe('narration fit (scene.narration.does_not_fit)', () => {
  let context: ValidationContext;
  before(() => {
    context = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
  });

  const doc = (scenes: unknown[]) =>
    JSON.stringify({
      contract: 'clipforge.animation-document',
      version: 2,
      width: 1080,
      height: 1920,
      fps: 30,
      brand: 'pixel',
      audio: {
        narration: {
          narrationRevisionId: 'c1000000-0000-4000-8000-000000000001',
          transcriptRevisionId: 'd1000000-0000-4000-8000-000000000001',
          transcriptContentHash: '420774904d3036f160628322d5062ec04abeae33b6aa2c4f77d4d908f8b554b5',
        },
      },
      scenes: scenes.map((timing, i) => ({
        id: `a0000000-0000-4000-8000-00000000000${i + 1}`,
        name: `Cena ${i + 1}`,
        kind: 'template',
        template: { id: 'basic.title-card', version: 1 },
        timing,
        props: { title: 'Teste' },
      })),
    });

  const codes = (scenes: unknown[]) =>
    validateDocument(doc(scenes), context)
      .issues.filter((i) => i.code === 'scene.narration.does_not_fit')
      .map((i) => `${i.path}@${i.actual}`);

  test('the tolerance is exactly 3 frames on the shorter side', () => {
    assert.equal(NARRATION_CUT_TOLERANCE_FRAMES, 3);
    // Word 9 spans 72–101: cuts at 75 and 98 leave 3 frames on one side; 76 and 97 leave 4.
    for (const [cut, errors] of [[75, 0], [76, 1], [97, 1], [98, 0]] as const) {
      const found = codes([{ durationFrames: cut }, { wordStart: 10, wordEnd: 18 }]);
      assert.equal(found.length, errors, `corte em ${cut}: ${found}`);
    }
  });

  test('the document end is words_after_end, not this rule', () => {
    const result = validateDocument(doc([{ wordStart: 0, wordEnd: 4 }, { durationFrames: 40 }]), context);
    assert.deepEqual(
      result.issues.map((i) => i.code),
      ['audio.narration.words_after_end'],
    );
  });

  test('word-timed scenes fit by construction', () => {
    assert.deepEqual(codes([{ wordStart: 0, wordEnd: 4 }, { wordStart: 5, wordEnd: 9 }, { wordStart: 10, wordEnd: 18 }]), []);
  });

  test('the error carries the word, its frames and the cut', () => {
    const issue = validateDocument(doc([{ durationFrames: 90 }, { wordStart: 10, wordEnd: 18 }]), context).issues.find((i) => i.code === 'scene.narration.does_not_fit');
    assert.equal(issue?.path, '/scenes/0/timing/durationFrames');
    assert.deepEqual(issue?.expected, { word: 9, startFrame: 72, endFrame: 101, toleranceFrames: 3 });
    assert.equal(issue?.actual, 90);
  });
});

interface DataRenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

describe('narrated examples render (static)', () => {
  let mod: DataRenderModule;
  let tech: ResolvedComposition;
  let captions: ResolvedComposition;

  before(async () => {
    mod = await importTsx<DataRenderModule>('tests/helpers/data-render-entry.tsx');
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const fixtureContext = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
    const pixel = manifest.brands.find((b) => b.id === 'pixel')!;
    const context: ValidationContext = { ...fixtureContext, manifest, fonts: pixel.fonts.map((f) => ({ file: f.file, sha256: f.sha256 })) };
    const read = (name: string) => {
      const result = validateDocument(readFileSync(join(packageRoot, 'examples', name), 'utf8'), context);
      assert.deepEqual(result.issues, [], name);
      return result.composition!;
    };
    tech = read('tech-stage-demo.json');
    captions = read('caption-modes-demo.json');
  });

  test('tech-stage: progressive caption at the top shows spoken and upcoming words from frame 0', () => {
    const html = mod.renderFrame(tech, 0);
    assert.match(html, /data-cf-text="\/caption\/mode"/);
    assert.match(html, /data-cf-role="caption"/);
    assert.match(html, />Se</);
    // "oceano" (word 2) is still upcoming at frame 0: gray.
    assert.match(html, /color:#707070[^>]*>oceano/);
  });

  test('tech-stage: SelectionBox appears on the keyword once it is spoken', () => {
    const before = mod.renderFrame(tech, 5);
    const after = mod.renderFrame(tech, 15);
    assert.doesNotMatch(before, /border:3px solid #BE1622/);
    assert.match(after, /border:3px solid #BE1622/);
  });

  test('tech-stage: device labels, chips, spec table with crown, footnote and mascot', () => {
    const scene1 = mod.renderFrame(tech, 40);
    assert.match(scene1, /SENSOR/);
    assert.match(scene1, /data-cf-text="\/devices\/0\/label"/);
    const scene2 = mod.renderFrame(tech, 95);
    assert.match(scene2, /CAPTURA/);
    assert.match(scene2, /ANÁLISE/);
    const table = mod.renderFrame(tech, 101 + 60);
    assert.match(table, /PACÍFICO/);
    assert.match(table, /data-cf-text="\/table\/rows\/2\/values\/1"/);
    assert.match(table, /M8 58 L4 14/); // crown
    assert.match(table, /data-cf-text="\/footnote"/);
  });

  test('caption modes: punch uppercase with keyword yellow, pill keyword pill, minimal lowercase', () => {
    const punch = mod.renderFrame(captions, 15);
    assert.match(punch, /color:#FFD60A[^>]*>OCEANO/);
    const pill = mod.renderFrame(captions, 70);
    assert.match(pill, /background:#BE1622[^>]*>mar/);
    const minimal = mod.renderFrame(captions, 165);
    assert.match(minimal, />calor</);
  });

  test('frames are pure: any seek order gives the same markup', () => {
    const frames = [0, 15, 44, 72, 130, 200, 249];
    const forward = frames.map((f) => mod.renderFrame(captions, f));
    const backward = [...frames].reverse().map((f) => mod.renderFrame(captions, f)).reverse();
    assert.deepEqual(backward, forward);
  });

  test('no narration: the caption draws nothing', () => {
    const silent: ResolvedComposition = { ...captions, words: null };
    assert.doesNotMatch(mod.renderFrame(silent, 15), /data-cf-role="caption"/);
  });

  test('zero-length words render on their frame, without NaN', () => {
    // Words of fixtures/transcripts/narration-zero-length (3, "Engineers", and
    // 7, "Done.", have start = end) in place of the example's narration.
    const zero = JSON.parse(readFileSync(join(fixturesRoot, 'transcripts', 'narration-zero-length.snapshot.json'), 'utf8')) as typeof transcript;
    const words = zero.words.map((w) => ({ index: w.index, text: w.text, ...wordFrames(w.startSeconds, w.endSeconds) }));
    const composition: ResolvedComposition = { ...captions, words };
    const punch = mod.renderFrame(composition, 30); // punch scene, frames 0–45
    assert.match(punch, />ENGINEERS</);
    const pill = mod.renderFrame(composition, 75); // pill scene, frames 45–101
    assert.match(pill, />Done</);
    for (const html of [punch, pill]) assert.doesNotMatch(html, /NaN|Infinity/);
  });
});

// Whisper can return words with start = end (F4 E2E: "Engineers" 6.04–6.04 s).
// Shared fixture: animation/fixtures/transcripts/narration-zero-length.snapshot.json,
// also run through both validators (documents/*/narration-zero-length-word*).
describe('caption: zero-length words', () => {
  const zero = JSON.parse(readFileSync(join(fixturesRoot, 'transcripts', 'narration-zero-length.snapshot.json'), 'utf8')) as typeof transcript;
  const ZERO: ResolvedWord[] = zero.words.map((w) => ({ index: w.index, text: w.text, ...wordFrames(w.startSeconds, w.endSeconds) }));

  test('a zero-length word still occupies one frame', () => {
    assert.deepEqual(wordFrames(1.0, 1.0), { startFrame: 30, endFrame: 31 });
    assert.deepEqual(wordFrames(2.51, 2.51), { startFrame: 75, endFrame: 76 });
    assert.deepEqual(wordFrames(6.04, 6.04), { startFrame: 181, endFrame: 182 });
    assert.equal(wordAnchor(ZERO[3]), 30);
    for (const w of ZERO) assert.ok(Number.isInteger(w.startFrame) && w.endFrame > w.startFrame, w.text);
  });

  test('every word is shown exactly once, each chunk for at least a frame, in every mode', () => {
    for (const mode of CAPTION_MODES) {
      const chunks = captionChunks(ZERO, 0, 90, chunkRules(mode));
      assert.deepEqual(chunks.flatMap((c) => c.words.map((w) => w.index)), ZERO.map((w) => w.index), mode);
      for (const c of chunks) {
        assert.ok(Number.isInteger(c.showFrom) && Number.isInteger(c.showUntil), mode);
        assert.ok(c.showUntil > c.showFrom, `${mode}: "${texts(c.words)}"`);
      }
      for (let i = 1; i < chunks.length; i++) assert.ok(chunks[i - 1].showUntil <= chunks[i].showFrom, mode);
      // The zero-length "Engineers" is on screen on its frame; so is the last word "Done.".
      assert.ok(activeChunk(chunks, 30)?.words.some((w) => w.text === 'Engineers'), mode);
      assert.ok(activeChunk(chunks, 75)?.words.some((w) => w.text === 'Done.'), mode);
    }
  });

  test('punch pairs the zero-length word with the word starting on the same frame', () => {
    const chunks = captionChunks(ZERO, 0, 90, chunkRules('punch'));
    assert.deepEqual(chunks.map((c) => texts(c.words)), ['Did you', 'know?', 'Engineers taped', 'it here.', 'Done.']);
  });

  test('chunks that would start on the same frame are merged past the limits instead of dropped', () => {
    // Three words on frame 30: punch pairs two (merge limit 2); the third would
    // start on the same frame and leave the pair with no frame on screen.
    const crowded = [word(0, 'a', 30, 31), word(1, 'b', 30, 31), word(2, 'c', 30, 42)];
    assert.deepEqual(mergeShortGroups(groupWords(crowded, chunkRules('punch')), chunkRules('punch')).map((g) => g.length), [2, 1]);
    const chunks = captionChunks(crowded, 0, 60, chunkRules('punch'));
    assert.deepEqual(chunks.map((c) => texts(c.words)), ['a b c']);
    assert.deepEqual([chunks[0].showFrom, chunks[0].showUntil], [30, 48]);
    // A clause break does not merge short chunks (rule 3), but a zero-length
    // clause end sharing its frame with the next word must still be drawn.
    const clause = [word(0, 'relay?', 30, 31), word(1, 'Engineers', 30, 42)];
    assert.deepEqual(captionChunks(clause, 0, 60, chunkRules('progressive')).map((c) => texts(c.words)), ['relay? Engineers']);
    // Groups clamped to the window start count as starting together.
    assert.deepEqual(mergeSimultaneousGroups([[word(0, 'x', 8, 12)], [word(1, 'y', 9, 14)], [word(2, 'z', 20, 25)]], 10).map((g) => g.length), [2, 1]);
  });
});
