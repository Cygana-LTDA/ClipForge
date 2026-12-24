// The same frame of a hosted layer that moves, grows, turns and is at 50%, all at once, has the same pixels whatever was
// drawn before it (docs/index.html#animacao-determinismo). The real renderer, on the GPU and by software: without the
// guard of the host the second shows the difference in far more pixels.
//
//   python scripts/run_tests.py animation-integration -- test/integration/moved-layer/moved-layer.test.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { buildSync } from 'esbuild';
import { prepareExample } from '../../../../scripts/lib/example-input.ts';
import { assertPageHealthy, captureFrame, seekFrame } from '../../../lib/browser.mjs';
import { Cleanup } from '../../../lib/lifecycle.mjs';
import { decodePng } from '../../../lib/png.mjs';
import { captureSettings, openRuntimePage, startBrowsers } from '../../../lib/render.mjs';
import { acquire, release } from '../lock.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const LOCK_OWNER = 'moved-layer';
const SCENE = 60;
// Scene 1: a text, a stroke that draws itself and an icon. Scene 2: a text and strokes with no guard of their own.
// In each: moving, holding the pose while something else changes and, in the first, at rest.
const FRAMES = [1, 20, 41, 55, 67, 76, 79, 80, 100, 103];
// Each one comes after a big jump: that is where a drawing kept from the frame before would show.
const JUMPS = [103, 1, 80, 20, 79, 100, 41, 76, 55, 67];

const id = n => 'f1c00000-0000-4000-8000-' + String(n).padStart(12, '0');
const layer = (n, element, props) => ({ id: id(n), element: { id: element, version: 1 }, startFrame: 0, endFrame: SCENE, z: n % 100, props });
// Straight lines on purpose: every frame lands on fractions of a pixel. Then it holds the pose, and from frame 50 it is at
// rest, with no style at all.
const track = (from, to, rest) => ({ points: [{ frame: 0, value: from }, { frame: 36, value: to, curve: 'hold' }, { frame: 50, value: rest }] });
const move = (n, content, pivotX, pivotY) => layer(n, 'motion.move', {
  content: id(content), pivotX, pivotY,
  x: track(-61.7, 25.168, 0), y: track(38.3, -7.456, 0), rotation: track(-23.5, 15.992, 0), scale: track(0.62, 1.1384, 1), opacity: track(0.5, 0.5, 1),
});
const text = (n, value, y, size) => layer(n, 'basic.text', { text: value, x: 540, y, size });
const scene = (n, layers) => ({ id: id(n), name: 'Cena ' + n, kind: 'layers', timing: { durationFrames: SCENE }, layers });

const DOCUMENT = {
  contract: 'clipforge.animation-document', version: 2, width: 1080, height: 1920, fps: 30, brand: 'pixel',
  scenes: [
    scene(1, [
      layer(101, 'diagram.line-draw', { points: [{ x: 90, y: 260 }, { x: 930, y: 1540 }], strokeWidth: 5, drawFrames: 1 }),
      text(102, 'Movimento é ritmo', 420, 92),
      layer(103, 'diagram.line-draw', { points: [{ x: 260, y: 980 }, { x: 430, y: 800 }, { x: 610, y: 990 }, { x: 820, y: 830 }], strokeWidth: 9, arrow: 'end', drawFrames: 48 }),
      layer(104, 'diagram.icon-draw', { name: 'gear', x: 400, y: 1240, size: 280, strokeWidth: 7, drawFrames: 6 }),
      move(110, 102, 540, 420), move(111, 103, 540, 900), move(112, 104, 540, 1380),
    ]),
    scene(2, [text(202, 'Movimento é ritmo', 420, 92), move(210, 202, 540, 420)]),
  ],
};
// `test.bare` is not in the catalogue, so it and its host enter the second scene after the document is validated. A
// composition has every default written.
const TEST_LAYERS = [layer(201, 'test.bare', {}), layer(203, 'test.bare', {}), move(211, 203, 540, 960)];

function prepare(software) {
  const folder = mkdtempSync(path.join(tmpdir(), 'clipforge-moved-'));
  let prepared;
  try {
    const file = path.join(folder, 'document.json');
    writeFileSync(file, JSON.stringify(DOCUMENT));
    prepared = prepareExample(file, { software });
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
  const { base, composition, scratch, workDir } = prepared;
  composition.scenes[1].layers.push(...TEST_LAYERS);
  const script = buildSync({
    absWorkingDir: HERE, entryPoints: ['page.tsx'], bundle: true, write: false, format: 'iife', platform: 'browser', target: ['chrome120'],
    jsx: 'automatic', define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'silent',
  }).outputFiles[0].contents;
  writeFileSync(path.join(path.dirname(base.runtime.entry), 'runtime.js'), script);
  const input = {
    ...base,
    profile: 'frame',
    runtime: { ...base.runtime, bundleSha256: createHash('sha256').update(script).digest('hex') },
    capture: { method: 'beginFrame', fallback: null, format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
  };
  return { input, privateDir: path.join(workDir, 'browser'), close: () => rmSync(scratch, { recursive: true, force: true }) };
}

function difference(a, b) {
  const [one, other] = [decodePng(a), decodePng(b)];
  const channels = one.data.length / (one.width * one.height);
  let pixels = 0;
  let levels = 0;
  for (let i = 0; i < one.data.length; i += channels) {
    let worst = 0;
    for (let c = i; c < i + channels; c++) worst = Math.max(worst, Math.abs(one.data[c] - other.data[c]));
    if (worst > 0) pixels++;
    levels = Math.max(levels, worst);
  }
  return `${pixels} px diferentes, até ${levels} níveis de 255`;
}

before(() => acquire(LOCK_OWNER, { log: message => process.stderr.write(message + '\n') }));
after(() => release(LOCK_OWNER));

for (const software of [false, true]) {
  test(`camada que anda, cresce, gira e fica a 50%: quadro igual em ordem, aos saltos e sozinho (${software ? 'software' : 'GPU'})`, async () => {
    const { input, privateDir, close } = prepare(software);
    const cleanup = new Cleanup();
    try {
      const { browsers, method } = await startBrowsers(input, { privateDir }, 1, { cleanup, protocol: { warning() {} }, ctx: { aborted: null } });
      const draw = async frames => {
        const { page, session, state } = await openRuntimePage(input, browsers[0], method, {});
        const images = new Map();
        for (const frame of frames) {
          const where = { frame };
          await seekFrame(session, frame, { beginFrame: true, where });
          images.set(frame, await captureFrame(session, { method, ...captureSettings(input), where }));
          assertPageHealthy(state, where);
        }
        await page.close();
        return images;
      };
      const inOrder = await draw(FRAMES);
      const jumping = await draw(JUMPS);
      const problems = [];
      for (const frame of FRAMES) {
        const expected = inOrder.get(frame);
        const alone = (await draw([frame])).get(frame);
        for (const [how, image] of [['aos saltos', jumping.get(frame)], ['sozinho, em página nova', alone]]) {
          if (!expected.equals(image)) problems.push(`quadro ${frame} ${how}: ${difference(expected, image)}`);
        }
      }
      assert.deepEqual(problems, []);
      assert.equal(new Set([...inOrder.values()].map(image => image.toString('base64'))).size, FRAMES.length, 'a cena não se moveu');
    } finally {
      await cleanup.run();
      close();
    }
  });
}
