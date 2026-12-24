// The text family in the horizontal: what the layout keeps for any text. The pixels belong to the golden suite `horizontal-text`.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { brands } from '../src/brand/index.ts';
import { wideAcronymLayout } from '../src/elements/text/acronym-reveal/logic.ts';
import { CAPTION_MODES } from '../src/elements/text/caption/chunks.ts';
import { brandCaptionLines, CAPTION_MODE_STYLE, WIDE_BRAND_CAPTION, WIDE_CAPTION_MIN, WIDE_CAPTION_SIZE, wideCaptionLines, WIDE_WINDOW_CAPTION, windowCaptionLines } from '../src/elements/text/caption/layout.ts';
import { titleLayout } from '../src/elements/text/scene-title/logic.ts';
import { columnOf, lineLeft } from '../src/elements/text/shared/column.ts';
import { balanced, placeWords, textWidth, type TypeFace } from '../src/elements/text/shared/glyphs.ts';
import { oneLineSize } from '../src/elements/text/word-rotate/logic.ts';
import { frameFormat } from '../src/frame-formats.ts';

const { textArea, captionArea } = frameFormat('horizontal') as { textArea: NonNullable<ReturnType<typeof frameFormat>['textArea']>; captionArea: NonNullable<ReturnType<typeof frameFormat>['captionArea']> };
const area = { width: captionArea.right - captionArea.left, height: captionArea.bottom - captionArea.top };
const faces: TypeFace[] = brands.map(({ fonts, look }) => ({ family: fonts.find(({ token }) => token === 'display')!.family, weight: look.title.weight }));
/** One word, a usual block and the longest one the grouping by sense makes (40 characters). */
const BLOCKS = ['sol', 'o calor do sol', 'transformações extraordinariamente longas'].map((text) => text.split(' '));

describe('a legenda na horizontal', () => {
  test('todo modo fica na faixa, em até duas linhas, com 56 px ou mais', () => {
    for (const face of faces) {
      for (const words of BLOCKS) {
        for (const mode of CAPTION_MODES) {
          const texts = mode === 'punch' ? words.map((word) => word.toUpperCase()) : words;
          const { size, lines } = wideCaptionLines(face, mode, texts, new Set([0]), WIDE_CAPTION_SIZE[mode]);
          assert.ok(size >= WIDE_CAPTION_MIN && lines.length <= 2 && lines.length * size * CAPTION_MODE_STYLE[mode].lineHeight <= area.height, `${face.family} ${mode}: ${words}`);
          assert.deepEqual(lines.flat(), texts.map((_, i) => i));
          for (const line of lines) assert.ok(textWidth(face, line.map((i) => texts[i]).join(' '), size) <= area.width, `${face.family} ${mode}: ${words}`);
        }
        const { padding, lineHeight } = WIDE_BRAND_CAPTION;
        const pill = brandCaptionLines(face, words, WIDE_BRAND_CAPTION.size, true, WIDE_BRAND_CAPTION);
        assert.ok(pill.size >= WIDE_CAPTION_MIN && pill.lines.length <= 2 && pill.size * (pill.lines.length * lineHeight + padding.top + padding.bottom) <= area.height);
        assert.ok(pill.lines.every((line) => line.width + 2 * padding.x * pill.size <= area.width));
        const window = windowCaptionLines(face, words, WIDE_WINDOW_CAPTION.size, WIDE_WINDOW_CAPTION);
        assert.ok(window.size >= WIDE_CAPTION_MIN && window.lines.length <= 2);
      }
    }
  });
});

describe('títulos na horizontal', () => {
  const [face] = faces;

  test('as linhas ficam parecidas, sem uma palavra sozinha embaixo, e o título cabe em duas', () => {
    const words = 'O mapa que ninguém terminou de desenhar'.split(' ');
    const width = textWidth(face, words.join(' '), 100) - 10;
    assert.equal(placeWords(face, words, 100, width)[1].words.length, 1);
    const lines = balanced(width, (room) => placeWords(face, words, 100, room));
    assert.equal(lines.length, 2);
    assert.ok(lines[1].words.length > 1 && lines.every((line) => line.width <= width));
    const column = columnOf('left', 'post', true);
    const title = titleLayout(face, 'Antes de escolher a rota do navio, desenhe [[o mapa]] inteiro do oceano', column.width, 120, 'pill', true);
    assert.ok(title.size >= 64 && title.lines.length === 2 && title.lines.every((line) => line.width <= column.width));
  });

  test('a coluna fica dentro da área de texto, e a do centro no meio da tela', () => {
    for (const align of ['left', 'center'] as const) {
      const { left, width } = columnOf(align, 'post', true);
      assert.ok(left >= textArea.left && left + width <= textArea.right, align);
    }
    assert.equal(lineLeft('center', 400, 'post', true), 760);
  });

  test('frase e palavra vão lado a lado só quando a letra continua grande', () => {
    assert.equal(oneLineSize(10, 1580, 128), 128);
    assert.equal(oneLineSize(16, 1580, 128), 98);
    assert.equal(oneLineSize(30, 1580, 128), null);
    assert.equal(oneLineSize(30, 1580, 52), 52);
  });

  test('a sigla de seis letras abre em duas colunas, sem uma palavra sobre a outra e dentro da tela', () => {
    for (const each of faces) {
      const items = Array.from('CLIPES', (letter) => ({ letter, word: 'Internacionalmente' }));
      const { open, height, linkLeft, linkWidth, wordLeft, wordWidth, wordSize, shift } = wideAcronymLayout(each, items, 400, 180, 960);
      assert.equal(new Set(open.map(({ y }) => y)).size, 3);
      assert.ok(shift![0] === 0 && shift![2] === 0 && shift![3] === shift![5]);
      assert.ok(wordSize >= 40 && linkLeft + linkWidth < wordLeft && wordLeft + wordWidth < open[3].x, each.family);
      assert.ok(open[0].x > textArea.left && wordLeft + shift![3] + wordWidth <= textArea.right, each.family);
      assert.ok(open[0].y - height / 2 >= textArea.top && open[5].y + height / 2 <= captionArea.top, each.family);
    }
  });
});
