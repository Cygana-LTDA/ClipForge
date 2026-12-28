// The versions of the text elements that keep what the author wrote and stay inside the margins: marker-highlight v2,
// kinetic-word-stack v2, scene-title v3, basic.text v3, formula-block v2, source-footnote v2 and the hook of
// keyword-pill.scene v4. The pixels are in the golden suite text-fit.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { fittedSize, roomAt } from '../src/elements/text/formula-block/logic.ts';
import { travelWithin } from '../src/elements/text/kinetic-word-stack/logic.ts';
import { markedParagraphs } from '../src/elements/text/marker-highlight/logic.ts';
import { columnAt } from '../src/elements/text/shared/column.ts';
import { fitParagraphs, paragraphs, placeParagraphs } from '../src/elements/text/shared/glyphs.ts';
import { LINT_RULERS } from '../src/lint/math.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { hookText, hookTokens } from '../src/templates/keyword-pill/hook.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const FACE = { family: 'Exo 2', weight: 600 };
const NBSP = '\u00a0';
const composition = validateExample(JSON.parse(generateManifestText()) as AnimationManifest, 'text-fit-demo.json').composition!;
const [marker, stack, title] = composition.scenes;

let draw: (composition: ResolvedComposition, frame: number) => string;
before(async () => {
  const mod = await importTsx('tests/helpers/media-render-entry.tsx');
  draw = (what, frame) => mod.renderWithAssets(what, frame, {});
});

describe('the line breaks of the author', () => {
  test('a line break and a space that does not break are kept', () => {
    assert.deepEqual(paragraphs(`Seu  backup\nabre${NBSP}hoje`), [['Seu', 'backup'], ['abre hoje']]);
    assert.deepEqual(markedParagraphs(`Seu backup\n[[abre${NBSP}hoje]]?`), { texts: [['Seu', 'backup'], ['abre hoje?']], marked: new Set([2]) });
    const lines = placeParagraphs(FACE, [['Seu', 'backup'], ['abre hoje?']], 104, 810);
    assert.deepEqual(lines.map(({ words }) => words.map(({ index }) => index)), [[0, 1], [2]], 'the words count through the paragraphs');
  });

  test('the size falls until the paragraphs fit, and never asks for fewer lines than they are', () => {
    assert.equal(fitParagraphs(FACE, [['a'], ['b'], ['c']], 810, 2, 104), 104);
    assert.ok(fitParagraphs(FACE, [['Disponibilidade'.repeat(3)]], 810, 3, 104) < 104);
  });

  test('marker-highlight v2 draws the two lines; v1 joined them', () => {
    const v1 = structuredClone(composition);
    (v1.scenes[0] as any).layers[1].element.version = 1;
    const lines = (what: ResolvedComposition) => {
      const html = draw(what, marker.startFrame + 40);
      return html.slice(html.indexOf('data-cf-text="/text"')).split(/<span style="position:absolute;left:[\d.]+px;top:/).slice(1).map((line) => line.replaceAll(/<svg.*|<[^>]*>|^\d+px">/g, '').replaceAll(/\s+/g, ' ').trim());
    };
    assert.deepEqual(lines(composition), ['Seu backup', 'abre hoje?']);
    assert.notDeepEqual(lines(v1), lines(composition));
  });
});

describe('inside the margins', () => {
  const margins = { left: 70, right: 130 };

  test('columnAt: from x to the margin, or the same on both sides of it', () => {
    assert.deepEqual(columnAt('left', 120), { left: 120, width: 760 });
    assert.deepEqual(columnAt('center', 540), { left: 200, width: 680 });
    assert.deepEqual(columnAt('center', 300), { left: 70, width: 460 });
  });

  test('travelWithin: a gesture that comes from a side has only the room of that side', () => {
    const at = (left: number, right = left + 300) => ({ left, right });
    assert.equal(travelWithin('radial', 120, at(120), margins, 1080), 50);
    assert.equal(travelWithin('radial', 120, at(300), margins, 1080), 120);
    assert.equal(travelWithin('radial', 120, at(300, 900), margins, 1080), 50, 'the other side');
    assert.equal(travelWithin('cell', 120, at(300, 900), margins, 1080), 120, 'cell only comes from the left');
    assert.equal(travelWithin('drop', 120, at(70), margins, 1080), 120, 'from above there is room');
    assert.equal(travelWithin('radial', 120, at(40), margins, 1080), 0);
  });

  test('kinetic-word-stack v2 starts at x and no word passes the margin on the way', () => {
    const { conservative } = LINT_RULERS.vertical;
    for (let frame = 0; frame < 50; frame++) {
      const lefts = [...draw(composition, stack.startFrame + frame).matchAll(/left:([\d.-]+)px[^>]*>(?:Copia|Testa|Abre)/g)].map(([, left]) => Number(left));
      const moved = [...draw(composition, stack.startFrame + frame).matchAll(/translate\((-?[\d.]+)px/g)].map(([, dx]) => Number(dx));
      for (const left of lefts) assert.ok(left + Math.min(0, ...moved) >= conservative.left - 1, `quadro ${frame}: ${left} ${moved}`);
    }
  });

  test('the formula: the room its anchor leaves, and a size that never goes under 40 px', () => {
    assert.equal(roomAt('center', 540, margins, 1080), 820);
    assert.equal(roomAt('left', 540, margins, 1080), 410);
    assert.equal(roomAt('right', 540, margins, 1080), 470);
    assert.equal(fittedSize(110, 700, 820), 110, 'it fits: the size asked for');
    assert.equal(fittedSize(110, 1640, 820), 55);
    assert.equal(fittedSize(110, 9000, 820), 40);
    assert.equal(fittedSize(30, 9000, 820), 30, 'the author asked for less');
  });

  test('basic.text v3 has a width of its own', () => {
    const html = draw(composition, title.startFrame + 10);
    assert.match(html, /width:460px/);
  });

  test('label.source-footnote v2 is born inside the safe area, v1 where it was', () => {
    const { templates: _, elements } = JSON.parse(generateManifestText()) as AnimationManifest;
    const top = (version: number) => (elements.find((entry) => entry.id === 'label.source-footnote' && entry.version === version)!.props.top as { default: number }).default;
    const { frame, minimum } = LINT_RULERS.vertical;
    assert.equal(top(1), 1746);
    assert.ok(top(2) + 2 * 24 * 1.3 <= frame.bottom - minimum.bottom, `duas linhas do tamanho padrão a partir de ${top(2)}`);
  });
});

test('scene-title v3: the keyword in the color of the author, not of the brand', () => {
  const html = draw(composition, title.startFrame + 30);
  assert.match(html, /color:#00E5FF[^>]*>teste|color:var[^>]*>teste|#[0-9A-F]{6}[^>]*>teste/i);
  const plain = structuredClone(composition);
  delete (plain.scenes[2] as any).layers[1].props.keywordColor;
  assert.notEqual(draw(plain, title.startFrame + 30), html);
});

describe('the hook of keyword-pill.scene v4', () => {
  test('what touches the keyword goes with it', () => {
    assert.deepEqual(hookTokens('Testou o [[backup]], de verdade?', true).slice(0, 4), [
      { kind: 'word', text: 'Testou', keyword: false }, { kind: 'word', text: 'o', keyword: false },
      { kind: 'word', text: 'backup', keyword: true, tail: ',' }, { kind: 'word', text: 'de', keyword: false },
    ]);
    assert.deepEqual(hookTokens('Já («[[backup]]»)', true).at(-1), { kind: 'word', text: 'backup', keyword: true, lead: '(«', tail: '»)' });
    assert.deepEqual(hookTokens('[[Teste]]\nhoje', true).map(({ kind }) => kind), ['word', 'break', 'word']);
  });

  test('a space that does not break holds its two words, and the text read is the one written', () => {
    assert.equal(hookTokens(`em 2${NBSP}dias`, true).length, 2);
    assert.equal(hookText(hookTokens('Testou o [[backup]], de verdade?', true)), 'Testou o backup, de verdade?');
  });

  test('the versions already published keep the comma apart', () => {
    assert.deepEqual(hookTokens('o [[backup]], de').map((token) => ('text' in token ? token.text : '|')), ['o', 'backup', ',', 'de']);
  });
});
