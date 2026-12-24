// The picture of the way (`npm run path`): whose walk it is, its times and what it says. How it looks is checked by eye.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { markFrames, nodeTimes, pathHtml, walkFacts, walkPicture } from '../scripts/lib/path-graph.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { validateExample } from './helpers/example-context.ts';

describe('picture of a way', () => {
  let tall: ResolvedComposition;
  let wide: ResolvedComposition;
  before(() => {
    const manifest = JSON.parse(generateManifestText());
    [tall, wide] = ['path-demo.json', 'path-wide-demo.json'].map((name) => validateExample(manifest, name).composition!);
  });

  test('the element, or a layer it takes, by place or by id, gives the same walk', () => {
    const { layers } = tall.scenes[0] as unknown as { layers: { id: string }[] };
    for (const asked of ['0/2', layers[2].id.toUpperCase(), layers[3].id]) assert.deepEqual(walkPicture(tall, asked).walk.path, walkPicture(tall, '0/3').walk.path);
    assert.equal(walkPicture(tall, '0/3=Volta').heading, 'Volta');
    assert.throws(() => walkPicture(tall, '0/1'), (error: Error) => error instanceof ExampleError && error.message.includes('0/3 (motion.path)'));
  });

  test('a node has the time of its point, and the marks are a tenth of a second apart until there are too many', () => {
    assert.deepEqual(nodeTimes(walkPicture(tall, '0/3')), [6, 46, 90]);
    assert.deepEqual(markFrames({ from: 5, to: 13 }, 30), { every: 0.1, frames: [5, 8, 11, 13] });
    assert.equal(markFrames({ from: 0, to: 600 }, 30).every, 0.5);
    assert.ok(markFrames({ from: 0, to: 36_000 }, 30).frames.length <= 82);
  });

  test('says what the eye may miss: the end out of the screen and the caption under the way', () => {
    assert.match(walkFacts(walkPicture(wide, '0/5'), wide, 30).join(' '), /Começa fora da tela\. Atenção: termina fora da tela\./);
    const picture = walkPicture(tall, '0/3');
    assert.doesNotMatch(walkFacts(picture, tall, 30).join(' '), /Atenção/);
    const box = { left: 380, top: 560, right: 580, bottom: 680 };
    assert.match(walkFacts(picture, tall, 30, [{ frame: 0, box }, { frame: 46, box }]).join(' '), /passa sobre a legenda, a partir de 1,53 s/);
  });

  test('the page has the times and no broken number', () => {
    const picture = { ...walkPicture(tall, '0/3=<b>'), image: 'file:///a.png', facts: ['A & B'] };
    const html = pathHtml([picture], tall, 30);
    for (const text of ['0,2 s', '1,53 s', '3 s', '&lt;b>', 'A &amp; B']) assert.ok(html.includes(text), text);
    assert.doesNotMatch(html, /NaN|undefined|Infinity/);
  });
});
