// The lists of layer hosting that are written twice, in layer-hosting.ts and in AnimationLayerHosting.cs, against the fixture
// both languages read. tests/motion-move.test.ts compares the same list with the catalogue: a new ground fails there until it
// is in GROUND_ELEMENTS, then here until it is in the fixture, and then in AnimationLayerHostingTests.cs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { GROUND_ELEMENTS, REPEATABLE_ELEMENTS, SQUASH_ELEMENTS } from '../src/validate/layer-hosting.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

const shared = JSON.parse(readFileSync(join(fixturesRoot, 'layer-hosting', 'cases.json'), 'utf8')) as { grounds: string[]; squash: string[]; repeatable: string[] };

test('the grounds motion.move refuses are the ones of the shared fixture (add a new one to it and to the C# list)', () => {
  assert.deepEqual([...GROUND_ELEMENTS].sort(), [...shared.grounds].sort());
});

test('what motion.move squashes is the list of the shared fixture, in the order the message names it', () => {
  assert.deepEqual(SQUASH_ELEMENTS, shared.squash);
});

test('what motion.pattern repeats is the list of the shared fixture', () => {
  assert.deepEqual(REPEATABLE_ELEMENTS, shared.repeatable);
});

test('nothing that motion.pattern repeats points to a part of itself by id: the copies would share it', () => {
  const root = join(fixturesRoot, '..', 'src', 'elements');
  for (const id of REPEATABLE_ELEMENTS) {
    const folder = join(root, ...id.split('.'));
    for (const file of readdirSync(folder).filter((name) => /\.tsx?$/.test(name))) assert.doesNotMatch(readFileSync(join(folder, file), 'utf8'), /url\(#|useSvgId|useId\(/, `${id}: ${file}`);
  }
});
