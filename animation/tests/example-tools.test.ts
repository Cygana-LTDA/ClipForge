// The dev tools around the examples: which frames a sheet shows, what two hash files have in common, how a finished file
// takes the place of another, and the runtime each run bundles for itself. No browser: the drawing is checked by eye.
import { after, before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { bundleRuntime, bundleRuntimeSync } from '../scripts/build-runtime.ts';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { importExample } from '../scripts/lib/import-example.ts';
import { areasOf, momentsOf } from '../scripts/lib/moments.ts';
import { FIGURES, NARRATED, posesOf } from '../scripts/lib/poses.ts';
import { compareFrameHashes, formatPsnr, parseFrameHashes, parsePsnr } from '../scripts/lib/frame-hashes.ts';
import { checkFree, placeResult } from '../scripts/lib/place-result.ts';
import { parseSeeds, patternMoments, withSeed } from '../scripts/lib/seeds.ts';
import { checkFrames, parseFrames, spreadFrames } from '../scripts/lib/sheet-frames.ts';
import { sheetHtml } from '../scripts/lib/sheet.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { validateDocument } from '../src/validate/document.ts';
import { exampleContext } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

const example = (name: string) => JSON.parse(readFileSync(join(packageRoot, 'examples', name), 'utf8'));

describe('sheet of poses', () => {
  test('every character of the engine gives a valid document, with one frame per state and side', () => {
    const context = exampleContext(JSON.parse(generateManifestText()));
    for (const who of FIGURES) {
      const { brand, scenes, poses } = posesOf(who, '#FFFFFF');
      const result = validateDocument(JSON.stringify({ ...example(NARRATED), brand, scenes }), context);
      assert.deepEqual(result.issues, [], who);
      assert.equal(poses.length, scenes.length, who);
      const frames = poses.flatMap(({ right, left }) => [right, left]);
      assert.equal(new Set(frames).size, frames.length, who);
      assert.ok(frames.every((frame) => frame < result.composition!.durationFrames), who);
    }
  });
});

describe('moments of a document', () => {
  const composition = (name: string) => {
    const text = readFileSync(join(packageRoot, 'examples', name), 'utf8');
    return validateDocument(text, exampleContext(JSON.parse(generateManifestText()))).composition!;
  };

  test('phrases, states and gestures come with the frame of the word they are tied to', () => {
    const piece = composition('support-desk-person-demo.json');
    const moments = momentsOf(piece);
    const start = (text: string) => piece.words!.find((word) => word.text === text)!.startFrame;
    const of = (kind: string) => moments.filter((moment) => moment.kind === kind);
    assert.deepEqual(of('frase').map(({ text }) => text), ['Ter uma cópia não basta.', 'Conecte o HD, escolha um arquivo e abra.', 'Abriu?', 'Agora sim, é backup.']);
    assert.deepEqual(of('estado').map(({ frame, text }) => [frame, text]), [
      [0, 'pixel-person: worried'], [start('Ter'), 'pixel-person: talking'], [piece.words!.find((word) => word.text === 'abra.')!.endFrame, 'pixel-person: listening'],
      [start('Abriu?'), 'pixel-person: relieved'], [start('Agora'), 'pixel-person: talking'], [piece.words!.find((word) => word.text === 'backup.')!.endFrame, 'pixel-person: relieved'],
    ]);
    // The frame the document also has says nothing when the word is there.
    assert.deepEqual(of('gesto').filter(({ text }) => text.startsWith('scene.support-desk')).map(({ frame, text }) => [frame, text.split(' ')[1]]),
      [[start('Conecte'), '/plugAtWord'], [start('escolha'), '/filesAtWord'], [start('arquivo'), '/testAtWord'], [start('Abriu?'), '/doneAtWord']]);
    assert.deepEqual(moments.map(({ frame }) => frame), moments.map(({ frame }) => frame).toSorted((a, b) => a - b));
  });

  test('without narration the frames of the props count from the start of the scene', () => {
    const piece = composition('narrative-demo.json');
    const { startFrame, props } = piece.scenes.find((scene) => scene.kind === 'template' && scene.template.id === 'story.myth-truth') as any;
    assert.ok(momentsOf(piece).some(({ frame, text }) => text === 'story.myth-truth /stampAt' && frame === startFrame + props.stampAt));
  });

  test('the area of a thing holds it in every frame it was seen in', () => {
    const box = (left: number, right: number) => ({ name: 'hd', scene: 0, layer: 2, box: { left, top: 10, right, bottom: 40 } });
    assert.deepEqual(areasOf([{ frame: 0, boxes: [box(5, 20)] }, { frame: 9, boxes: [box(15, 60), box(70, 80)] }]), [{ name: 'hd', scene: 0, layer: 2, left: 5, top: 10, right: 80, bottom: 40, frames: [0, 9] }]);
  });
});

describe('an example saved in a project', () => {
  const text = readFileSync(join(packageRoot, 'examples', 'media-lottie-demo.json'), 'utf8');
  const ids = ['f5a00000-0000-4000-8000-000000000005', 'f5a00000-0000-4000-8000-000000000006'];
  const files = ids.map((assetId, i) => ({ assetId, fileName: `parte ${i}.json`, read: () => new Uint8Array([i]) }));
  const given = (i: number) => `aaaaaaaa-0000-4000-8000-00000000000${i}`;
  const answer = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

  /** The API, as far as the command goes: new ids for the files, and the routes it was asked for. */
  function api(refuse?: { status: number; body: unknown }) {
    const asked: { route: string; body: any }[] = [];
    const call = (async (url: string, { body }: { body: any }) => {
      const route = url.replace('http://clip/api/animation', '');
      asked.push({ route, body });
      if (route === '/projects') return answer(201, { id: 'p1' });
      if (route.includes('/assets')) return answer(201, { asset: { assetId: given(body[0]) }, created: true });
      if (refuse) return answer(refuse.status, refuse.body);
      return answer(201, { revision: { id: 'r1', number: 1, warnings: [{ severity: 'warning', code: 'x.y', path: '/a', message: 'veja' }] } });
    }) as unknown as typeof fetch;
    return { asked, call };
  }

  test('each file is imported and the revision has the new ids and nothing else changed', async () => {
    const { asked, call } = api();
    const saved = await importExample({ api: 'http://clip/', documentText: text, files, project: { name: 'Teste' } }, call);
    assert.deepEqual(asked.map(({ route }) => route), ['/projects', '/projects/p1/assets?fileName=parte%200.json', '/projects/p1/assets?fileName=parte%201.json', '/projects/p1/revisions']);
    assert.equal(asked[3].body, text.replaceAll(ids[0], given(0)).replaceAll(ids[1], given(1)));
    assert.ok(ids.every((id) => text.includes(id) && !asked[3].body.includes(id)));
    assert.deepEqual([saved.projectId, saved.revisionId, saved.warnings], ['p1', 'r1', ['  warning x.y /a: veja']]);
  });

  test('an existing project is used, and the message of the API comes out', async () => {
    const { asked, call } = api({ status: 422, body: { code: 'animation.document_invalid', error: 'inválido', issues: [{ severity: 'error', code: 'props.required', path: '/scenes/0', message: 'falta' }] } });
    await assert.rejects(importExample({ api: 'http://clip', documentText: text, files, project: { id: 'p9' } }, call), /422 animation\.document_invalid[^]*props\.required \/scenes\/0/);
    assert.equal(asked[0].route, '/projects/p9/assets?fileName=parte%200.json');
  });

  test('narration that only the tests have is refused before anything is created', async () => {
    const { asked, call } = api();
    const narrated = readFileSync(join(packageRoot, 'examples', 'support-desk-demo.json'), 'utf8');
    await assert.rejects(importExample({ api: 'http://clip', documentText: narrated, files: [], project: { name: 'x' } }, call), ExampleError);
    assert.deepEqual(asked, []);
  });
});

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

  test('labels are text, not markup', () => {
    assert.match(sheetHtml([{ label: '<b>&', image: join(packageRoot, 'a b.png') }], 1, 'x'), /a%20b\.png.*&lt;b>&amp;/);
  });
});

describe('variation sheet', () => {
  test('every pattern of the document gets the seed, and nothing else changes', () => {
    const before = example('pattern-demo.json');
    const after = withSeed(before, 5);
    const rules = after.scenes.flatMap((scene: any) => scene.layers).filter((layer: any) => layer.element.id === 'motion.pattern').map((layer: any) => layer.props.rule);
    assert.deepEqual(rules.map((rule: any) => rule.seed), [5, 5]);
    assert.deepEqual(before, example('pattern-demo.json'));
    assert.notDeepEqual(after, before);
    assert.throws(() => withSeed(example(NARRATED), 5), /não tem camada motion\.pattern/);
  });

  test('three moments of the first pattern, inside it', () => {
    const scene = { startFrame: 10, layers: [{ element: { id: 'basic.solid' }, startFrame: 0, endFrame: 90 }, { element: { id: 'motion.pattern' }, startFrame: 20, endFrame: 61 }] };
    assert.deepEqual(patternMoments({ scenes: [scene] } as never), [38, 50, 70]);
  });

  test('seeds keep the order asked; anything that is not a whole number is refused', () => {
    assert.deepEqual(parseSeeds('3, 1,3,2'), [3, 1, 2]);
    for (const text of ['', '1,', '-1', '1.5', 'a', '1,2,3,4,5,6,7,8,9,10,11,12,13']) assert.throws(() => parseSeeds(text), ExampleError, text);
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
