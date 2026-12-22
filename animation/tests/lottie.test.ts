// Validator of Lottie assets (src/validate/lottie.ts): the cases shared with the C# twin, and the player itself on
// what the validator accepts.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import * as lottie from '../src/validate/lottie.ts';
import { fixturesRoot } from './helpers/fixtures.ts';
import { applyLottieCase, lottieCases } from './helpers/lottie-cases.ts';

const cases = lottieCases();
const encode = (value: unknown) => new TextEncoder().encode(typeof value === 'string' ? value : JSON.stringify(value));
const pairs = (bytes: Uint8Array) => lottie.validateLottie(bytes).issues.map((issue) => `${issue.code} ${issue.path}`).sort();
const expected = (issues: [string, string][]) => issues.map(([code, path]) => `${code} ${path}`).sort();

describe('Lottie validator', () => {
  test('the shared fixture has the same tables as the code (the C# twin checks them too)', () => {
    assert.deepEqual(cases.layerTypes, [...lottie.LOTTIE_LAYER_TYPES]);
    assert.deepEqual(cases.maskModes, [...lottie.LOTTIE_MASK_MODES]);
    assert.deepEqual(cases.shapes, lottie.LOTTIE_SHAPES);
  });

  for (const item of cases.cases) {
    test(item.name, () => {
      const result = lottie.validateLottie(encode(applyLottieCase(cases.base, item)));
      assert.deepEqual(result.issues.map((issue) => `${issue.code} ${issue.path}`).sort(), expected(item.issues));
      assert.equal(result.info !== null, item.issues.length === 0);
    });
  }

  for (const item of cases.texts) test(item.name, () => assert.deepEqual(pairs(encode(item.text)), expected(item.issues)));

  test('size, rate and frames of an accepted file', () => {
    assert.deepEqual(lottie.validateLottie(encode(cases.base)).info, { width: 200, height: 200, frameRate: 60, frames: 60 });
  });

  test('a BOM is accepted; invalid UTF-8 and more than 2 MiB are not', () => {
    const bytes = encode(cases.base);
    assert.deepEqual(pairs(new Uint8Array([0xef, 0xbb, 0xbf, ...bytes])), []);
    assert.deepEqual(pairs(new Uint8Array([0x22, 0xff, 0x22])), ['json.invalid ']);
    assert.deepEqual(pairs(encode({ ...(cases.base as object), nm: 'a'.repeat(lottie.MAX_LOTTIE_BYTES) })), ['json.invalid ']);
  });

  test('the accepted shape items, layer types and blend modes are the ones the pinned player knows', () => {
    // Read from the player's source: a version bump that adds or drops one shows up here.
    const source = readFileSync(join(fixturesRoot, '..', 'node_modules', 'lottie-web', 'build', 'player', 'lottie_light.js'), 'utf8');
    const modifiers = [...source.matchAll(/ShapeModifiers\.registerModifier\('(\w+)'/g)].map((match) => match[1]);
    const search = source.slice(source.indexOf('SVGShapeElement.prototype.searchShapes = '), source.indexOf('SVGShapeElement.prototype.renderInnerContent = '));
    const drawn = [...search.matchAll(/\.ty === '(\w+)'/g)].map((match) => match[1]).filter((type) => !['ms'].includes(type));
    assert.deepEqual([...new Set(drawn)].sort(), Object.keys(lottie.LOTTIE_SHAPES).sort());
    for (const type of modifiers) assert.ok(type in lottie.LOTTIE_SHAPES, type);
    assert.equal(/registerEffect\(\d/.test(source), false, 'o player light não registra efeitos');
    assert.match(source, new RegExp(`${lottie.MAX_LOTTIE_BLEND_MODE}: 'luminosity'\\s*\\};`));
  });
});
