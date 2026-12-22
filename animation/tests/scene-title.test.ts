// Layout of text.scene-title (src/elements/text/scene-title/logic.ts).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { titleLayout, titleParts, TITLE_LINES } from '../src/elements/text/scene-title/logic.ts';
import { COLUMN, columnOf, lineLeft } from '../src/elements/text/shared/column.ts';
import { AD_FREE_AREA } from '../src/lint/math.ts';

describe('text.scene-title', () => {
  const face = { family: 'Exo 2', weight: 600 } as const;

  test('the marked words are one part, with the punctuation that touches them', () => {
    assert.deepEqual(titleParts('Você sabe o nome [[dessa peça?]]').at(-1), { text: 'dessa peça?', keyword: true });
    assert.deepEqual(titleParts('Quando [[abre]], vale').map((part) => part.text), ['Quando', 'abre,', 'vale']);
  });

  test('without an area the column is the one of v1; in an ad, it is the free area', () => {
    for (const align of ['left', 'center'] as const) {
      assert.equal(columnOf(align), COLUMN[align]);
      const { left, width } = columnOf(align, 'ad');
      assert.deepEqual([left, left + width], [AD_FREE_AREA.left, AD_FREE_AREA.right]);
    }
    assert.equal(lineLeft('left', 300, 'ad'), 120);
    assert.equal(lineLeft('center', 300, 'ad'), 300);
  });

  test('it breaks in up to three lines inside the column, in every shape', () => {
    for (const shape of ['color', 'key', 'cut', 'tag', 'pill'] as const) {
      const { size, lines } = titleLayout(face, 'Antes de automatizar, desenhe a [[exceção]]', 810, 116, shape);
      assert.ok(lines.length <= TITLE_LINES && lines.every((line) => line.width <= 810), shape);
      assert.ok(size >= 52, shape);
    }
  });
});
