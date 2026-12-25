import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { barShares } from '../src/elements/data/bar-reveal/logic.ts';
import { iconStrokes } from '../src/elements/diagram/icon-draw/icons.ts';
import { captionToneIssues } from '../src/lint/caption-tone.ts';
import { iconAt } from '../src/templates/flow/handoff/icons.ts';
import { TextWobbleLint } from '../src/lint/text-wobble.ts';

/** The new version only adds `added` to the published one, which stays as it was. */
function adds(id: string, version: number, added: string[]): void {
  const at = (n: number) => [...elementEntries, ...templateEntries].find((entry) => entry.id === id && entry.version === n)!;
  const before = Object.keys(at(version - 1).props);
  assert.deepEqual(Object.keys(at(version).props), [...before, ...added]);
}

test('the options come in new versions, and the published ones do not take them', () => {
  adds('basic.text', 2, ['anchor']);
  adds('data.bar-reveal', 2, ['max']);
  adds('diagram.icon-draw', 2, []);
  adds('map.reveal', 2, ['centerLongitude']);
  adds('text.caption', 6, ['keywordTextColor']);
});

test('the laptop of v2 closes its base; v1 and the other icons draw what they drew', () => {
  const base = (version: number) => iconStrokes('laptop', 0, 0, 100, version)[1].map(({ x, y }) => [x, y]);
  assert.deepEqual(base(1), [[8, 68], [92, 68], [12, 78], [8, 68]]);
  assert.deepEqual(base(2), [[8, 68], [92, 68], [88, 78], [12, 78], [8, 68]]);
  assert.deepEqual(iconStrokes('gear', 0, 0, 100, 2), iconStrokes('gear', 0, 0, 100));
});

test('flow.handoff v3 and dev-board.scene v3 take the closed laptop; their older versions do not', () => {
  adds('flow.handoff', 3, []);
  adds('dev-board.scene', 3, []);
  // Centered on (50, 50) with size 100, the box is the 0..100 grid itself.
  assert.deepEqual(iconAt('laptop', 50, 50, 100), iconStrokes('laptop', 0, 0, 100, 1));
  assert.deepEqual(iconAt('laptop', 50, 50, 100, 2), iconStrokes('laptop', 0, 0, 100, 2));
  assert.deepEqual(iconAt('router', 50, 50, 100, 2), iconAt('router', 50, 50, 100));
});

test('a chosen maximum fills the track by the share of it, and no value passes it', () => {
  const series = { id: 's', points: [[0, 70], [1, 35]] } as unknown as Parameters<typeof barShares>[0];
  assert.deepEqual(barShares(series, ['a', 'b']).shares, [1, 0.5]);
  assert.deepEqual(barShares(series, ['a', 'b'], 100).shares, [0.7, 0.35]);
  assert.throws(() => barShares(series, ['a', 'b'], 60), /maior que o máximo 60/);
});

describe('a keyword hard to read in its pill', () => {
  const issues = (version: number, props: Record<string, unknown>) => captionToneIssues({ width: 1080, height: 1920, brand: 'pixel', words: [],
    scenes: [{ kind: 'layers', startFrame: 30, layers: [{ element: { id: 'text.caption', version }, startFrame: 0, props: { mode: 'pill', color: 'fg', keywords: [1], ...props } }] }] } as unknown as ResolvedComposition);

  test('white letters on a light pill warn; dark letters or the brand pill do not', () => {
    const [issue] = issues(6, { keywordColor: '#FFD60A' });
    assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.caption.keyword_contrast', '/scenes/0/layers/0/props/keywordTextColor', 30]);
    assert.equal(issues(5, { keywordColor: '#FFD60A' })[0].path, '/scenes/0/layers/0/props/keywordColor');
    assert.deepEqual(issues(6, { keywordColor: '#FFD60A', keywordTextColor: 'bg' }), []);
    assert.deepEqual(issues(5, {}), []);
    assert.deepEqual(issues(6, { keywordColor: '#FFD60A', keywords: [] }), []);
  });
});

describe('a text that wobbles through a link', () => {
  const layer = (id: string, element: string, props: Record<string, unknown>) => ({ id, element: { id: element, version: 1 }, startFrame: 0, endFrame: 90, z: 0, props });
  const wobble = (amount: number) => ({ value: 0, wobble: { amount, hz: 0.5, smooth: 0.8, seed: 7 } });
  function issues(source: Record<string, unknown>, link: Record<string, unknown>) {
    const lint = new TextWobbleLint({ width: 1080, height: 1920, durationFrames: 90, words: null, scenes: [{ kind: 'layers', startFrame: 0, endFrame: 90, durationFrames: 90,
      layers: [layer('a', 'basic.text', {}), layer('s', 'motion.move', { content: 'other', ...source }), layer('m', 'motion.move', { content: 'a', x: link })] }] } as unknown as ResolvedComposition);
    lint.add(0, [{ scene: 0, layer: 0, text: 'Oi', lines: [{ left: 240, top: 900, right: 840, bottom: 1000 }] } as unknown as Parameters<TextWobbleLint['add']>[1][number]]);
    return lint.issues();
  }
  const value = (to: number) => ({ link: 'other.value', of: 's', prop: 'x', from: [0, 10], to: [0, to] });

  test('of a value of another layer, as much wider as the link makes it', () => {
    const [issue] = issues({ x: wobble(4) }, value(20));
    assert.deepEqual([issue.path, issue.actual], ['/scenes/0/layers/2/props', '8.0 px']);
    assert.match(issue.hint!, /vínculo/);
    assert.deepEqual(issues({ x: wobble(4) }, value(10)), []);
    assert.deepEqual(issues({ x: { value: 3 } }, value(40)), []);
  });

  test('of where a point of another layer is', () => {
    const [issue] = issues({ x: wobble(8) }, { link: 'other.x', of: 's', at: [540, 960], from: [0, 100], to: [0, 100] });
    assert.equal(issue.actual, '8.0 px');
  });
});
