// `text.reading_speed` counts only text the viewer reads for the first time (user decision of 17/12/2026):
// a value identical to one of the previous scene, or repeated inside the same props, does not count again.
// The shared fixture documents/valid/reading-speed-persistent-text runs the same rule in C# and TypeScript;
// these tests pin the helper and the effect on the real examples (persistent stages and maps).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { before, describe, test } from 'node:test';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { countNewWords, countWords, visibleTexts } from '../src/validate/props.ts';
import { validateDocument } from '../src/validate/document.ts';
import { exampleContext, validateExample } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

let manifest: AnimationManifest;

before(() => {
  manifest = JSON.parse(generateManifestText());
});

function readingWarnings(name: string): string[] {
  const result = validateExample(manifest, name);
  assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), [], name);
  return result.issues.filter((issue) => issue.code === 'text.reading_speed').map((issue) => issue.path);
}

describe('text.reading_speed: only new text counts', () => {
  test('a value already on screen in the previous scene does not count', () => {
    assert.equal(countNewWords(['Caixa', 'Internet', 'Fila cresce'], new Set(['Caixa', 'Internet'])), 2);
  });

  test('a value repeated in the same props counts once', () => {
    assert.equal(countNewWords(['BR', 'PT', 'BR', 'PT', 'BR'], new Set()), 2);
  });

  test('whole values are compared, not words: a changed title counts in full', () => {
    assert.equal(countNewWords(['Caixa Internet Sistema e o Técnico'], new Set(['Caixa Internet Sistema'])), 6);
  });

  test('comparison is exact (case and spacing matter, as on screen)', () => {
    assert.equal(countNewWords(['caixa', 'Caixa '], new Set(['Caixa'])), 2);
  });

  test('richText contributes its visible text, so it matches the same plain text', () => {
    const schemas = { body: { type: 'richText', required: true, maxChars: 80, maxLines: 2 } } as const;
    const texts = visibleTexts({ body: 'O [[caixa]] parou' }, schemas);
    assert.deepEqual(texts, ['O caixa parou']);
    assert.equal(countNewWords(texts, new Set(['O caixa parou'])), 0);
    assert.equal(countWords(' um  dois\ttrês\n'), 3);
  });

  test('flow.handoff demo: the persistent stage no longer warns after the first scene', () => {
    // Before: /scenes/0, /scenes/3 and /scenes/8. Scene 0 still warns: it is the first time the labels appear and
    // it carries the props of later phases (trace, merge, close), which the validator cannot tell are hidden
    // (references/template-flow-handoff.md, "Armadilhas").
    assert.deepEqual(readingWarnings('flow-handoff-demo.json'), ['/scenes/0/props']);
  });

  test('tech-stage.scene: the fixed labels of the stage warn when they appear and not again', () => {
    const demo = JSON.parse(readFileSync(join(packageRoot, 'examples', 'tech-stage-demo.json'), 'utf8'));
    const stage = demo.scenes[2];
    // The same stage three times, each too short for its words; the last one changes a single label.
    const scene = (n: number, props: unknown) => ({ ...stage, name: `Palco ${n}`, id: `a0000000-0000-4000-8000-00000000000${n}`, timing: { durationFrames: 30 }, props });
    const document = { ...demo, audio: undefined, scenes: [scene(1, stage.props), scene(2, stage.props), scene(3, { ...stage.props, footnote: 'Outra nota.' })] };
    const result = validateDocument(JSON.stringify(document), exampleContext(manifest));
    assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), []);
    assert.deepEqual(result.issues.filter((issue) => issue.code === 'text.reading_speed').map((issue) => issue.path), ['/scenes/0/props']);
  });

  test('maps.timeline demo: country codes repeated across keyframes and focus count once', () => {
    // Before: /scenes/1/layers/1/props (69 codes in 4 s = 17.25 words per second; 26 distinct = 6.5).
    assert.deepEqual(readingWarnings('maps-timeline-demo.json'), []);
  });
});
