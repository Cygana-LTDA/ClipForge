import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { cut, difference } from '../scripts/lib/preview-draw.ts';
import { atVersion, placeOf, previewItems, type ExampleDocument } from '../scripts/lib/preview-plan.ts';

const layer = (id: string, version: number) => ({ id: `${id}-${version}`, element: { id, version }, startFrame: 0, endFrame: 10 });
const examples = new Map<string, ExampleDocument>([
  ['a.json', { brand: 'pixel', scenes: [{ id: 's', layers: [layer('x.one', 1), layer('x.two', 3)] }, { id: 't', template: { id: 'x.three', version: 1 } }] }],
  ['b.json', { brand: 'pixel', scenes: [{ id: 'u', layers: [layer('x.one', 2)] }] }],
]);

describe('library pictures of the catalogue', () => {
  it('shows an entry in its own version, else in the nearest one, and says when no example has it', () => {
    assert.deepEqual(placeOf('x.one', 2, examples), { file: 'b.json', scene: 0, layer: 0, version: 2 });
    assert.deepEqual(placeOf('x.one', 3, examples), { file: 'b.json', scene: 0, layer: 0, version: 2 });
    assert.deepEqual(placeOf('x.two', 1, examples), { file: 'a.json', scene: 0, layer: 1, version: 3 });
    assert.deepEqual(placeOf('x.three', 1, examples), { file: 'a.json', scene: 1, version: 1 });
    assert.equal(placeOf('x.none', 1, examples), undefined);
    const document = examples.get('a.json')!;
    assert.equal(atVersion(document, placeOf('x.two', 1, examples)!, 1).scenes[0].layers[1].element.version, 1);
    assert.equal(document.scenes[0].layers![1].element.version, 3, 'the example itself does not change');
  });

  it('finds what the item draws and cuts close, without going out of the frame', () => {
    const blank = { width: 270, height: 480, channels: 3, data: new Uint8Array(270 * 480 * 3) };
    const drawn = { ...blank, data: blank.data.slice() };
    drawn.data.fill(200, (100 * 270 + 10) * 3, (100 * 270 + 30) * 3);
    const { box, points } = difference(drawn, blank);
    assert.deepEqual([box, points], [{ left: 40, top: 400, right: 120, bottom: 404 }, 20]);
    assert.deepEqual(difference(blank, blank), { box: null, points: 0 });
    const part = cut(box!);
    assert.ok(part.x === 0 && part.width >= 300 && part.height >= 300 && part.y < 400 && part.y + part.height > 404);
    assert.deepEqual(cut({ left: 0, top: 0, right: 1080, bottom: 1900 }), { x: 0, y: 0, width: 1080, height: 1920 });
  });

  it('has an example for every entry of the catalogue (examples/parts-demo.json shows the loose parts)', async () => {
    const items = await previewItems();
    assert.deepEqual(items.filter(({ place }) => !place).map(({ key }) => key), []);
    assert.equal(new Set(items.map(({ stamp }) => stamp)).size, items.length);
  });
});
