// The dev tools around the examples: which frames a sheet shows, what two hash files have in common, how a finished file
// takes the place of another, and the runtime each run bundles for itself. No browser: the drawing is checked by eye.
import { after, before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { bundleRuntime, bundleRuntimeSync } from '../scripts/build-runtime.ts';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { compareFrameHashes, formatPsnr, parseFrameHashes, parsePsnr } from '../scripts/lib/frame-hashes.ts';
import { checkFree, placeResult } from '../scripts/lib/place-result.ts';
import { checkFrames, clientVariants, parseFrames, spreadFrames } from '../scripts/lib/sheet-frames.ts';
import { sheetHtml } from '../scripts/lib/sheet.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { validateDocument } from '../src/validate/document.ts';
import { exampleContext } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

const example = (name: string) => JSON.parse(readFileSync(join(packageRoot, 'examples', name), 'utf8'));

describe('frames of a sheet', () => {
  test('nine frames spread over the piece, with both ends, and no repeats in a short one', () => {
    assert.deepEqual(spreadFrames(81), [0, 10, 20, 30, 40, 50, 60, 70, 80]);
    assert.deepEqual(spreadFrames(3), [0, 1, 2]);
    assert.deepEqual(spreadFrames(1), [0]);
  });

  test('the list is sorted and without repeats; anything else is refused', () => {
    assert.deepEqual(parseFrames('60, 0,30,30'), [0, 30, 60]);
    for (const text of ['', '1,', 'a', '-1', '1.5']) assert.throws(() => parseFrames(text), ExampleError, text);
    assert.throws(() => checkFrames([10, 90], 90), /quadro\(s\) 90 fora do documento, que vai do 0 ao 89/);
  });

  test('one document per client, all valid, changing only who stands there', () => {
    const document = example('support-desk-person-demo.json');
    const { scene, layer, variants } = clientVariants(document);
    assert.deepEqual(variants.map(({ who }) => who), [...CLIENTS]);
    const context = exampleContext(JSON.parse(generateManifestText()));
    for (const { who, edit } of variants) {
      const copy = edit(document);
      assert.equal(copy.scenes[scene].layers[layer].props.who, who);
      assert.deepEqual(validateDocument(JSON.stringify(copy), context).issues.filter(({ severity }) => severity === 'error'), [], who);
      Object.assign(copy.scenes[scene].layers[layer], structuredClone(document.scenes[scene].layers[layer]));
      assert.deepEqual(copy, document);
    }
  });

  test('no client is an error, and several ask which one', () => {
    assert.throws(() => clientVariants(example('gesture-demo.json')), /character\.client/);
    const crowd = example('clients-demo.json');
    assert.throws(() => clientVariants(crowd), /8 camadas/);
    const id = crowd.scenes[0].layers[3].id;
    assert.equal(clientVariants(crowd, id).layer, 3);
    assert.throws(() => clientVariants(crowd, 'x'), ExampleError);
  });

  test('labels are text, not markup', () => {
    assert.match(sheetHtml([{ label: '<b>&', image: join(packageRoot, 'a b.png') }], 1, 'x'), /a%20b\.png.*&lt;b>&amp;/);
  });
});

describe('hash files', () => {
  const list = (frames: Record<number, string>, environment = {}) =>
    parseFrameHashes(JSON.stringify({ environment, frames: Object.entries(frames).map(([frame, sha256]) => ({ frame: Number(frame), sha256 })) }), 'a');

  test('only the frames count: the environment of the run does not', () => {
    const { different, compared } = compareFrameHashes(list({ 0: 'a', 1: 'b' }, { pid: 1 }), list({ 0: 'a', 1: 'b' }, { pid: 2 }));
    assert.deepEqual([compared, different], [2, []]);
  });

  test('tells the frames that changed from the ones only one file has, whatever the format', () => {
    const golden = parseFrameHashes(JSON.stringify({ environment: {}, frames: { 0: 'a', 2: 'x', 10: 'z' } }), 'b');
    assert.deepEqual(compareFrameHashes(list({ 0: 'a', 2: 'c', 3: 'd' }), golden), { compared: 2, different: [2], onlyFirst: [3], onlySecond: [10] });
  });

  test('a file without frames is refused, never read as «all equal»', () => {
    for (const text of ['x', 'null', '{}', '{"frames":[]}', '{"frames":[{"frame":0}]}', '{"frames":{"a":"b"}}']) assert.throws(() => parseFrameHashes(text, 'f'), ExampleError, text);
  });

  test('reads the PSNR log of FFmpeg by frame', () => {
    const values = parsePsnr('n:1 mse_avg:0.00 mse_y:0.00 psnr_avg:inf psnr_y:inf \nn:2 mse_avg:1.12 psnr_avg:47.64 psnr_y:46.9 \n');
    assert.deepEqual([...values], [[0, Number.POSITIVE_INFINITY], [1, 47.64]]);
    assert.equal(formatPsnr(values.get(1)), '47,6 dB');
  });
});

describe('placing a finished file', () => {
  let folder: string;
  before(() => {
    folder = mkdtempSync(join(tmpdir(), 'clipforge-place-'));
  });
  after(() => rmSync(folder, { recursive: true, force: true }));

  test('never overwrites; --replace keeps every old one under its own name', () => {
    const [fresh, out] = [join(folder, 'fresh.mp4'), join(folder, 'deep', 'video.mp4')];
    const put = (text: string, replace: boolean) => {
      writeFileSync(fresh, text);
      return placeResult(fresh, out, replace);
    };
    assert.equal(put('1', false), null);
    assert.throws(() => put('2', false), /já existe/);
    assert.throws(() => checkFree(out, false), ExampleError);
    assert.equal(readFileSync(out, 'utf8'), '1');
    put('2', true);
    put('3', true);
    const read = (name: string) => readFileSync(join(folder, 'deep', name), 'utf8');
    assert.deepEqual([read('video.mp4'), read('video.anterior-1.mp4'), read('video.anterior-2.mp4')], ['3', '1', '2']);
    // A copy that fails leaves the old file in place and nothing half written behind.
    assert.throws(() => placeResult(join(folder, 'missing.mp4'), out, true));
    assert.equal(read('video.mp4'), '3');
    assert.equal(readdirSync(join(folder, 'deep')).length, 3);
  });
});

test('the bundle a run makes for itself is the one of `npm run build`', async () => {
  assert.deepEqual(bundleRuntimeSync(), await bundleRuntime());
});
