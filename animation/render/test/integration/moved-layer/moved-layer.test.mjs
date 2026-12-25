// The same frame of a hosted layer that moves, grows, turns and is at 50%, all at once, has the same pixels whatever was
// drawn before it (docs/index.html#animacao-determinismo), in the two formats. The real renderer, on the GPU and by software: without the
// guard of the host the second shows the difference in far more pixels.
//
//   python scripts/run_tests.py animation-integration -- test/integration/moved-layer/moved-layer.test.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { buildSync } from 'esbuild';
import { prepareExample } from '../../../../scripts/lib/example-input.ts';
import { blockEntry } from '../../../../src/elements/basic/block/manifest.ts';
import { textEntry } from '../../../../src/elements/basic/text/manifest.ts';
import { iconDrawEntry } from '../../../../src/elements/diagram/icon-draw/manifest.ts';
import { lineDrawEntry } from '../../../../src/elements/diagram/line-draw/manifest.ts';
import { assertPageHealthy, captureFrame, evaluate, seekFrame } from '../../../lib/browser.mjs';
import { captureSize, HORIZONTAL, VERTICAL } from '../../../lib/format.mjs';
import { Cleanup } from '../../../lib/lifecycle.mjs';
import { decodePng } from '../../../lib/png.mjs';
import { captureSettings, openRuntimePage, startBrowsers } from '../../../lib/render.mjs';
import { acquire, release } from '../lock.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const LOCK_OWNER = 'moved-layer';
const SCENE = 60;
// Scene 1: a text, a stroke that draws itself and an icon. Scene 2: a text and strokes with no guard of their own.
// In each: moving, holding the pose while something else changes and, in the first, at rest. Scene 3: a text that goes and
// comes back while it wobbles, and strokes that arrive with an elastic and a bounce.
const FRAMES = [1, 20, 41, 55, 67, 76, 79, 80, 100, 103, 124, 133, 151, 170];
// Each one comes after a big jump: that is where a drawing kept from the frame before would show.
const JUMPS = [103, 1, 170, 80, 20, 133, 79, 100, 151, 41, 76, 124, 55, 67];

const id = n => 'f1c00000-0000-4000-8000-' + String(n).padStart(12, '0');
const layer = (n, element, props) => ({ id: id(n), element: { id: element, version: 1 }, startFrame: 0, endFrame: SCENE, z: n % 100, props });
// Straight lines on purpose: every frame lands on fractions of a pixel. Then it holds the pose, and from frame 50 it is at
// rest, with no style at all.
const track = (from, to, rest) => ({ points: [{ frame: 0, value: from }, { frame: 36, value: to, curve: 'hold' }, { frame: 50, value: rest }] });
const move = (n, content, pivotX, pivotY) => layer(n, 'motion.move', {
  content: id(content), pivotX, pivotY,
  x: track(-61.7, 25.168, 0), y: track(38.3, -7.456, 0), rotation: track(-23.5, 15.992, 0), scale: track(0.62, 1.1384, 1), opacity: track(0.5, 0.5, 1),
});
const arrive = (from, to, curve, more) => ({ points: [{ frame: 0, value: from, curve }, { frame: 20, value: to }], ...more });
const wobble = (amount, hz) => ({ wobble: { amount, hz, smooth: 0.8, seed: 7 } });
const swing = (n, content, pivotX, pivotY) => layer(n, 'motion.move', {
  content: id(content), pivotX, pivotY,
  x: { value: 0, ...wobble(6, 1.5) }, y: arrive(-20, 20, 'ease-in-out', { repeat: { mode: 'ping-pong', finish: 'brake' }, ...wobble(4, 1.5) }), rotation: { value: 0, ...wobble(1.5, 0.7) },
});
const land = (n, content, pivotX, pivotY) => layer(n, 'motion.move', {
  // Beside `test.bare`: every prop is written.
  content: id(content), pivotX, pivotY, x: { value: 0 }, opacity: { value: 1 }, y: arrive(-700, 0, 'bounce(2,0.25)'), scale: arrive(0.6, 1, 'elastic(2,0.1)'), rotation: arrive(-8, 0, 'elastic(1,0.3)', { repeat: { mode: 'restart', passes: 2, pauseFrames: 9 } }),
});
// A layer that turns along a curve, with the line it leaves behind.
const walk = (n, content, nodes, anchorX, anchorY) => layer(n, 'motion.path', {
  path: { nodes }, progress: { points: [{ frame: 0, value: 0 }, { frame: 48, value: 1 }] }, layers: [{ content: id(content), anchorX, anchorY }], direction: 'rotate', line: 'stay', lineStyle: 'dashed',
});
const text = (n, value, y, size) => layer(n, 'basic.text', { text: value, x: 540, y, size });
const scene = (n, layers) => ({ id: id(n), name: 'Cena ' + n, kind: 'layers', timing: { durationFrames: SCENE }, layers });

const VERTICAL_SCREEN = {
  format: VERTICAL,
  scenes: [
    scene(1, [
      layer(101, 'diagram.line-draw', { points: [{ x: 90, y: 260 }, { x: 930, y: 1540 }], strokeWidth: 5, drawFrames: 1 }),
      text(102, 'Movimento é ritmo', 420, 92),
      layer(103, 'diagram.line-draw', { points: [{ x: 260, y: 980 }, { x: 430, y: 800 }, { x: 610, y: 990 }, { x: 820, y: 830 }], strokeWidth: 9, arrow: 'end', drawFrames: 48 }),
      layer(104, 'diagram.icon-draw', { name: 'gear', x: 400, y: 1240, size: 280, strokeWidth: 7, drawFrames: 6 }),
      move(110, 102, 540, 420), move(111, 103, 540, 900), move(112, 104, 540, 1380),
    ]),
    scene(2, [text(202, 'Movimento é ritmo', 420, 92), move(210, 202, 540, 420),
      text(204, 'Pela curva', 1500, 70), walk(212, 204, [{ x: 200, y: 1650 }, { x: 540, y: 1330 }, { x: 860, y: 1610 }], 540, 1500)]),
    scene(3, [text(302, 'Movimento é ritmo', 420, 92), swing(310, 302, 540, 420)]),
  ],
  // `test.bare` is not in the catalogue, so it and its host enter the second scene after the document is validated. A
  // composition has every default written.
  added: [[], [layer(201, 'test.bare', {}), layer(203, 'test.bare', {}), move(211, 203, 540, 960)], [layer(303, 'test.bare', {}), land(311, 303, 540, 960)]],
};

// The same proof lying down, with its own arrangement: the text on the left, the strokes on the right. The stroke and
// the icon enter with the defaults of their entry, like `test.bare`, so this does not wait for their horizontal.
const wideText = (n, value, y) => layer(n, 'basic.text', { text: value, x: 560, y, size: 104 });
const drawn = (n, { id: name, props }, own) =>
  layer(n, name, { ...Object.fromEntries(Object.entries(props).flatMap(([prop, schema]) => ('default' in schema ? [[prop, schema.default]] : []))), ...own });
const HORIZONTAL_SCREEN = {
  format: HORIZONTAL,
  scenes: [
    scene(1, [wideText(102, 'Movimento é ritmo', 300), move(110, 102, 560, 300)]),
    scene(2, [wideText(202, 'Movimento é ritmo', 300), move(210, 202, 560, 300),
      wideText(204, 'Pela curva', 760), walk(212, 204, [{ x: 330, y: 860 }, { x: 960, y: 640 }, { x: 1500, y: 880 }], 560, 760)]),
    scene(3, [wideText(302, 'Movimento é ritmo', 300), swing(310, 302, 560, 300)]),
  ],
  added: [
    [
      drawn(101, lineDrawEntry, { points: [{ x: 1000, y: 120 }, { x: 1810, y: 960 }], strokeWidth: 5, drawFrames: 1 }),
      drawn(103, lineDrawEntry, { points: [{ x: 1120, y: 640 }, { x: 1300, y: 430 }, { x: 1490, y: 650 }, { x: 1740, y: 470 }], strokeWidth: 9, arrow: 'end', drawFrames: 48 }),
      drawn(104, iconDrawEntry, { name: 'gear', x: 420, y: 560, size: 280, strokeWidth: 7, drawFrames: 6 }),
      move(111, 103, 1430, 540), move(112, 104, 560, 700),
    ],
    [layer(201, 'test.bare', {}), layer(203, 'test.bare', {}), move(211, 203, 960, 540)],
    [layer(303, 'test.bare', {}), land(311, 303, 960, 540)],
  ],
};

// Text, a stroke that draws itself and an icon in one group; in the second scene at 50%, with a group inside a group and strokes
// without a guard. Each scene moves for 45 frames and then rests.
const group = (n, layers, opacity, rest = 45) => {
  const still = (from, to) => ({ points: [{ frame: 0, value: from }, { frame: rest, value: to }] });
  return { ...layer(n, 'motion.move', {
    content: layers.map(id), pivotX: 540, pivotY: 640, x: still(-91.7, 0), y: still(53.3, 0), rotation: still(-27.5, 0), scale: still(0.62, 1),
    opacity: { points: [{ frame: 0, value: opacity, curve: 'hold' }, { frame: rest, value: 1 }] },
  }), element: { id: 'motion.move', version: 3 } };
};
const together = {
  frames: [1, 13, 30, 44, 52, 61, 74, 90, 104, 112],
  scenes: [scene(1, [layer(105, 'basic.solid', { color: 'bg' })]), scene(2, [layer(205, 'basic.solid', { color: 'bg' })])],
  added: [1, 2].map((s) => {
    const at = (k) => s * 100 + k;
    return [
      drawn(at(11), textEntry, { text: 'Tudo junto', x: 540, y: 420, size: 92 }),
      drawn(at(12), lineDrawEntry, { points: [{ x: 260, y: 780 }, { x: 430, y: 600 }, { x: 610, y: 790 }, { x: 820, y: 630 }], strokeWidth: 9, arrow: 'end', drawFrames: 40 }),
      drawn(at(13), iconDrawEntry, { name: 'gear', x: 400, y: 800, size: 220, strokeWidth: 7, drawFrames: 6 }),
      ...(s === 1 ? [group(at(20), [at(11), at(12), at(13)], 1)]
        : [layer(at(14), 'test.bare', {}), group(at(21), [at(13), at(14)], 0.7, 33), group(at(20), [at(11), at(12), at(21)], 0.5)]),
    ];
  }),
};

// Copies of a pattern: a group that arrives, scattered, one after another; and strokes without a guard, each at another point
// of a cycle.
const pattern = (n, content, rule) => layer(n, 'motion.pattern', { content: id(content), anchorX: 540, anchorY: 640, rule: { seed: 7, ...rule } });
const copies = {
  frames: [1, 9, 17, 31, 48, 61, 66, 79, 93, 111],
  scenes: together.scenes,
  added: [
    [
      drawn(111, textEntry, { text: 'Item', x: 540, y: 700, size: 60 }),
      drawn(113, iconDrawEntry, { name: 'gear', x: 480, y: 520, size: 120, strokeWidth: 7, drawFrames: 6 }),
      group(120, [111, 113], 0.5, 24),
      pattern(130, 120, {
        count: 9, place: { kind: 'scatter', area: { x: 100, y: 120, width: 880, height: 840 }, jitter: 0.05 }, time: { kind: 'delay', frames: 30, order: 'random' },
        vary: { scale: 0.3, rotation: 40, delay: 3 }, except: [{ index: 4, hidden: true }],
      }),
    ],
    [
      layer(214, 'test.bare', {}), group(221, [214], 1, 30),
      pattern(230, 221, { count: 5, place: { kind: 'circle', center: { x: 540, y: 540 }, radius: 210, start: -90, turn: true }, time: { kind: 'phase', cycle: 40, from: 5, frames: 40, order: 'forward' } }),
    ],
  ],
};

function prepare({ format, scenes, added }, software) {
  const folder = mkdtempSync(path.join(tmpdir(), 'clipforge-moved-'));
  let prepared;
  try {
    const file = path.join(folder, 'document.json');
    writeFileSync(file, JSON.stringify({ contract: 'clipforge.animation-document', version: 2, width: format.width, height: format.height, fps: 30, brand: 'pixel', scenes }));
    prepared = prepareExample(file, { software });
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
  const { base, composition, scratch, workDir } = prepared;
  composition.scenes.forEach((scene, i) => scene.layers.push(...added[i]));
  const script = buildSync({
    absWorkingDir: HERE, entryPoints: ['page.tsx'], bundle: true, write: false, format: 'iife', platform: 'browser', target: ['chrome120'],
    jsx: 'automatic', define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'silent',
  }).outputFiles[0].contents;
  writeFileSync(path.join(path.dirname(base.runtime.entry), 'runtime.js'), script);
  const input = {
    ...base,
    profile: 'frame',
    runtime: { ...base.runtime, bundleSha256: createHash('sha256').update(script).digest('hex') },
    capture: { method: 'beginFrame', fallback: null, format: 'png', quality: null, deviceScaleFactor: 1, ...captureSize(format, 1) },
  };
  return { input, privateDir: path.join(workDir, 'browser'),
    // Windows may hold the folder of the browser for a moment after it closes. Not rmSync: it would also stop this process from
    // letting go of what it holds, and trying again would never help.
    close: () => rm(scratch, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }) };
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

/** To look at them: the frames in order, in the folder named by CLIPFORGE_MOVED_FRAMES. */
function keepFrames({ format }, software, images, prefix) {
  mkdirSync(process.env.CLIPFORGE_MOVED_FRAMES, { recursive: true });
  for (const [frame, image] of images) writeFileSync(path.join(process.env.CLIPFORGE_MOVED_FRAMES, `${prefix}${format.name}-${software ? 'software' : 'gpu'}-${frame}.png`), image);
}

before(() => acquire(LOCK_OWNER, { log: message => process.stderr.write(message + '\n') }));
after(() => release(LOCK_OWNER));

const CASES = [
  ['camada que anda, cresce, gira e fica a 50%', [VERTICAL_SCREEN, HORIZONTAL_SCREEN], FRAMES, JUMPS],
  ['texto, traço e ícone num grupo que anda, cresce, gira e fica a 50%', [VERTICAL, HORIZONTAL].map(format => ({ format, ...together })), together.frames, [104, 1, 90, 44, 112, 13, 74, 52, 30, 61]],
  ['cópias de um padrão, em atraso e em fase', [VERTICAL, HORIZONTAL].map(format => ({ format, ...copies })), copies.frames, [79, 1, 111, 31, 66, 9, 93, 48, 17, 61]],
];
for (const [what, screens, frames, jumps] of CASES) for (const [screen, software] of screens.flatMap(screen => [[screen, false], [screen, true]])) {
  test(`${what}: quadro igual em ordem, aos saltos e sozinho (${screen.format.name}, ${software ? 'software' : 'GPU'})`, async t => {
    const { input, privateDir, close } = prepare(screen, software);
    // Not in the finally below: an error there would hide the frames that differ.
    t.after(close);
    const cleanup = new Cleanup();
    try {
      const { browsers, method } = await startBrowsers(input, { privateDir }, 1, { cleanup, protocol: { warning() {} }, ctx: { aborted: null } });
      const draw = async wanted => {
        const { page, session, state } = await openRuntimePage(input, browsers[0], method, {});
        const images = new Map();
        for (const frame of wanted) {
          const where = { frame };
          await seekFrame(session, frame, { beginFrame: true, where });
          images.set(frame, await captureFrame(session, { method, ...captureSettings(input), where }));
          assertPageHealthy(state, where);
        }
        await page.close();
        return images;
      };
      const inOrder = await draw(frames);
      const jumping = await draw(jumps);
      const { width, height } = decodePng(inOrder.get(frames[0]));
      assert.deepEqual({ width, height }, { width: screen.format.width, height: screen.format.height });
      if (process.env.CLIPFORGE_MOVED_FRAMES) keepFrames(screen, software, inOrder, frames === FRAMES ? '' : frames === copies.frames ? 'copias-' : 'grupo-');
      const problems = [];
      for (const frame of frames) {
        const expected = inOrder.get(frame);
        const alone = (await draw([frame])).get(frame);
        for (const [how, image] of [['aos saltos', jumping.get(frame)], ['sozinho, em página nova', alone]]) {
          if (!expected.equals(image)) problems.push(`quadro ${frame} ${how}: ${difference(expected, image)}`);
        }
      }
      assert.deepEqual(problems, []);
      assert.equal(new Set([...inOrder.values()].map(image => image.toString('base64'))).size, frames.length, 'a cena não se moveu');
    } finally {
      await cleanup.run();
    }
  });
}

test('o lint mede cada cópia: a que tem o texto coberto e a que fica fora da tela', async t => {
  // In a column, 70 px apart: the card of a copy starts 15 px above the middle of the text of the one before it, and hides
  // the rest: 51 of its 72 px. The last one is below the screen.
  const card = [drawn(111, blockEntry, { x: 390, y: 875, width: 300, height: 170, color: '#24506B' }), drawn(112, textEntry, { text: 'Entrega', x: 540, y: 960, size: 60 })];
  const column = { ...pattern(130, 120, { count: 4, place: { kind: 'line', from: { x: 475, y: 700 }, to: { x: 475, y: 910 } }, time: { kind: 'together' }, except: [{ index: 3, y: 2100 }] }) };
  column.props = { ...column.props, anchorY: 960 };
  const { input, privateDir, close } = prepare({ format: VERTICAL, scenes: together.scenes.slice(0, 1), added: [[...card, group(120, [111, 112], 1, 1), column]] }, true);
  t.after(close);
  const cleanup = new Cleanup();
  try {
    const { browsers, method } = await startBrowsers(input, { privateDir }, 1, { cleanup, protocol: { warning() {} }, ctx: { aborted: null } });
    const { session } = await openRuntimePage(input, browsers[0], method, {});
    await seekFrame(session, 40, { beginFrame: true, where: { frame: 40 } });
    const { copies: measured, texts } = await evaluate(session, 'window.__clipforgeLint.measure()');
    assert.deepEqual(measured.map(({ index, inside, covered }) => [index, inside, Math.round((covered?.share ?? 0) * 10) / 10]), [[0, true, 0.7], [1, true, 0.7], [2, true, 0], [3, false, 0]]);
    assert.deepEqual(texts.map(({ copy, ordinal, text: written }) => [copy.index, ordinal, written]), [0, 1, 2, 3].map(index => [index, 0, 'Entrega']));
  } finally {
    await cleanup.run();
  }
});
