// The acronym that opens, the line that pops and the dust (docs/planos/identidade-animacao-lotus.md): pure logic only.
// The pixels are in the golden suites `acronym`, `title-pop` and `particles`.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { brands } from '../src/brand/index.ts';
import { acronymLayout } from '../src/elements/text/acronym-reveal/logic.ts';
import { COLUMN } from '../src/elements/text/shared/column.ts';
import { textWidth } from '../src/elements/text/shared/glyphs.ts';
import { popLayout, popScale, POP_PADDING } from '../src/elements/text/title-pop/logic.ts';
import { CLEAR_FRAMES, particlesAt } from '../src/elements/texture/particles/logic.ts';

const FACE = { family: 'Exo 2', weight: 600 };

describe('text.acronym-reveal', () => {
  const items = [{ letter: 'C', word: 'circuito' }, { letter: 'F', word: 'fechado de' }, { letter: 'T', word: 'tele' }, { letter: 'V', word: 'visão' }];

  test('closed it is centered; open, one line per letter, with the words inside the column', () => {
    const { size, height, wordSize, closed, open, wordLeft, wordWidth } = acronymLayout(FACE, items, 760, 160);
    assert.equal(size, 160);
    const half = (i: number) => (textWidth(FACE, items[i].letter, 1) * size) / 2;
    assert.ok(Math.abs((closed[0].x - half(0) + closed[3].x + half(3)) / 2 - 540) < 0.01);
    for (let i = 1; i < items.length; i += 1) assert.ok(Math.abs(open[i].y - open[i - 1].y - height) < 0.01);
    assert.ok(Math.abs((open[0].y + open[3].y) / 2 - 760) < 0.01);
    for (const { word } of items) assert.ok(textWidth(FACE, word, 1) * wordSize <= wordWidth);
    assert.ok(wordLeft + wordWidth <= COLUMN.left.left + COLUMN.left.width + 0.01);
  });

  test('a wide acronym and a long word shrink to fit', () => {
    const wide = acronymLayout(FACE, Array.from({ length: 6 }, () => ({ letter: 'WM', word: 'extraordinariament' })), 760, 200);
    assert.ok(wide.size < 200);
    assert.ok(textWidth(FACE, 'extraordinariament', 1) * wide.wordSize <= wide.wordWidth);
  });
});

describe('text.title-pop', () => {
  test('starts at `from`, never passes 3% over the size and ends at exactly 1 in every brand', () => {
    for (const brand of brands) {
      const scales = Array.from({ length: 90 }, (_, frame) => popScale(frame, 0.9, brand.motion.spring, 30));
      assert.equal(scales[0], 0.9);
      assert.ok(Math.max(...scales) <= 1.03);
      assert.equal(scales[89], 1);
    }
  });

  test('the balloon fits the column even at the peak of the spring', () => {
    for (const text of ['Oi!', 'Oi! Vocês entregam hoje?', 'Funcionamento extraordinariamente simplificado']) {
      const { size, lines, width } = popLayout(FACE, text, 180, true);
      assert.ok(lines.length <= 3 && size >= 32, text);
      assert.ok((width + 2 * POP_PADDING.x * size) * 1.03 <= COLUMN.center.width + 0.01, text);
    }
  });
});

describe('texture.particles', () => {
  const field = { count: 60, seed: 7, x: 540, y: 900, radius: 120, reach: 320, life: 75, size: 14 };

  test('any frame alone gives the same specks, already full at frame 0', () => {
    const alone = particlesAt(field, 41);
    for (let frame = 0; frame < 41; frame += 1) particlesAt(field, frame);
    assert.deepEqual(particlesAt(field, 41), alone);
    assert.ok(particlesAt(field, 0).length > 30);
    assert.notDeepEqual(particlesAt({ ...field, seed: 8 }, 41), alone);
  });

  test('stay within the reach and the size asked', () => {
    for (let frame = 0; frame < 200; frame += 7) {
      for (const { x, y, r } of particlesAt(field, frame)) {
        assert.ok(Math.hypot(x - 540, y - 900) <= field.radius + field.reach);
        assert.ok(r <= field.size / 2);
      }
    }
  });

  test('a speck never jumps while it is on screen', () => {
    // One particle, frame by frame: the biggest step is far below the size of the path.
    const one = { ...field, count: 1 };
    for (let frame = 1; frame < 300; frame += 1) {
      const [a] = particlesAt(one, frame - 1);
      const [b] = particlesAt(one, frame);
      if (a && b) assert.ok(Math.hypot(a.x - b.x, a.y - b.y) < 12, `quadro ${frame}`);
    }
  });

  test('after the cleaning none is left', () => {
    assert.ok(particlesAt(field, 50, 50).length > 30);
    assert.equal(particlesAt(field, 50 + CLEAR_FRAMES, 50).length, 0);
    assert.equal(particlesAt(field, 400, 50).length, 0);
  });
});
