// Pixels of the scene transitions (opt-in: `npm run test:transitions`), through the real renderer and the built runtime:
//   1. the frame just before and the frame just after every transition of examples/transitions-demo.json have the hash
//      they have in the same document with hard cuts: a transition changes only its own frames. A frame of the middle
//      asked alone is the one drawn in sequence, with the video of the scene that leaves on its last frame;
//   2. the middle of a fade is (1 - p)·A + p·B of the two hard-cut frames, pixel by pixel. The two sides use the same
//      template, so a clipPath or gradient of one side used by the other would break the sum;
//   3. the same sum in the overlay profile, premultiplied: where both scenes are opaque, the middle is opaque.
//
//   node tests/golden/transitions.ts [--software] [--out <folder>]   (--out keeps the PNG frames)
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { packageRoot, prepareExample } from '../../scripts/lib/example-input.ts';
import { acquireHeavyLock } from '../../scripts/lib/heavy-lock.ts';
import type { ResolvedComposition } from '../../src/composition/types.ts';

/** 8-bit quantization of the two sides and of the sum. */
const TOLERANCE = 2;
/** The GPU antialiases a stray edge pixel differently inside an opacity group (1 in 2 million, off by 3, 21/12/2026). */
const STRAY = { pixels: 20, difference: 8 };
const SIZE = 1080 * 1920;

const args = process.argv.slice(2);
const unknown = args.filter((arg, i) => arg !== '--software' && arg !== '--out' && args[i - 1] !== '--out');
if (unknown.length > 0) throw new Error(`argumento desconhecido: ${unknown.join(' ')}`);
const software = args.includes('--software');
const outDir = args.includes('--out') ? resolve(args[args.indexOf('--out') + 1]) : undefined;

interface Doc {
  scenes: { transition?: unknown }[];
}
const cutsOnly = (doc: Doc): Doc => ({ ...doc, scenes: doc.scenes.map(({ transition: _, ...scene }) => scene) });

interface Captured {
  composition: ResolvedComposition;
  hash(frame: number): string;
  /** RGBA, not premultiplied. */
  pixels(frame: number): Buffer;
  close(): void;
}

function run(name: string, doc: Doc, build: (composition: ResolvedComposition) => Record<string, unknown>): { composition: ResolvedComposition; workDir: string; scratch: string } {
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-transitions-'));
  try {
    const file = join(folder, 'document.json');
    writeFileSync(file, JSON.stringify(doc));
    const { composition, scratch, workDir, base } = prepareExample(file, { software });
    const extra = build(composition);
    const output = Object.fromEntries(Object.entries({ frameHashesPath: 'frame-hashes.json', ...(extra.output as Record<string, string>) }).map(([key, value]) => [key, join(workDir, value)]));
    const input = join(scratch, 'render-input.json');
    writeFileSync(input, JSON.stringify({ ...base, encoder: null, audio: null, ...extra, output }));
    const result = spawnSync(process.execPath, [join(packageRoot, 'render', 'cli.mjs'), '--input', input], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
    if (result.status !== 0) throw new Error(`${name}: o renderer falhou (${result.status}): ${(result.stdout ?? '').trim().split('\n').pop()}\n${result.stderr}`);
    return { composition, workDir, scratch };
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

function ffmpeg(input: string[]): Buffer {
  const result = spawnSync('ffmpeg', ['-v', 'error', ...input, '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], { maxBuffer: SIZE * 4 + 1024 });
  if (result.status !== 0) throw new Error(`ffmpeg: ${result.stderr}`);
  return result.stdout;
}

function hashesOf(workDir: string): Map<number, string> {
  const file = JSON.parse(readFileSync(join(workDir, 'frame-hashes.json'), 'utf8')) as { frames: { frame: number; sha256: string }[] };
  return new Map(file.frames.map((entry) => [entry.frame, entry.sha256]));
}

const CAPTURE = { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 };

function stills(name: string, doc: Doc, frames: number[]): Captured {
  const { composition, workDir, scratch } = run(name, doc, () => ({ profile: 'frame', capture: CAPTURE, plan: { workers: 1, chunkFrames: null, chunks: [] }, frames, output: { framesDir: 'frames' } }));
  const hashes = hashesOf(workDir);
  const file = (frame: number) => join(workDir, 'frames', `frame-${frame}.png`);
  if (outDir) {
    mkdirSync(outDir, { recursive: true });
    for (const frame of frames) copyFileSync(file(frame), join(outDir, `${name}-${frame}.png`));
  }
  return { composition, hash: (frame) => hashes.get(frame)!, pixels: (frame) => ffmpeg(['-i', file(frame)]), close: () => rmSync(scratch, { recursive: true, force: true }) };
}

function overlay(name: string, doc: Doc): Captured {
  const { composition, workDir, scratch } = run(name, doc, ({ durationFrames }) => ({
    version: 3,
    profile: 'overlay',
    jobId: 'f6000000-0000-4000-8000-0000000000e3',
    capture: CAPTURE,
    plan: { workers: 1, chunkFrames: durationFrames, chunks: [{ index: 0, startFrame: 0, endFrame: durationFrames, worker: 0 }] },
    overlay: { startFrame: 0, endFrame: durationFrames },
    output: { partialPath: 'partial.mov', finalPath: 'overlay.mov' },
  }));
  const hashes = hashesOf(workDir);
  // A decoding seek gives the first frame at or after the time: half a frame earlier is exactly this one.
  const pixels = (frame: number) => ffmpeg(['-ss', String(Math.max(0, frame - 0.5) / 30), '-i', join(workDir, 'partial.mov'), '-frames:v', '1']);
  return { composition, hash: (frame) => hashes.get(frame)!, pixels, close: () => rmSync(scratch, { recursive: true, force: true }) };
}

/** Compares `mixed` with the weighted sum of the two frames, premultiplied, pixel by pixel. */
function checkSum(label: string, mixed: Buffer, a: Buffer, b: Buffer, p: number): void {
  let largest = 0;
  let stray = 0;
  for (let i = 0; i < SIZE * 4; i += 4) {
    const alpha = (1 - p) * a[i + 3] + p * b[i + 3];
    let worst = Math.abs(mixed[i + 3] - alpha);
    for (let c = i; c < i + 3; c++) {
      const expected = ((1 - p) * a[c] * a[i + 3] + p * b[c] * b[i + 3]) / 255;
      worst = Math.max(worst, Math.abs((mixed[c] * mixed[i + 3]) / 255 - expected));
    }
    largest = Math.max(largest, worst);
    if (worst > TOLERANCE) stray++;
  }
  check(stray <= STRAY.pixels && largest <= STRAY.difference, `${label}: soma esperada, diferença máxima ${largest.toFixed(2)}, ${stray} px acima de ${TOLERANCE}`);
}

const failures: string[] = [];
const check = (ok: boolean, message: string) => {
  console.log(`${ok ? 'ok    ' : 'FALHOU'} ${message}`);
  if (!ok) failures.push(message);
};

/** Middle frame of the linear fade into scene `i`, with its progress. */
function middle(composition: ResolvedComposition, i: number) {
  const { transition, startFrame } = composition.scenes[i];
  if (transition.kind !== 'fade' || transition.curve !== 'linear') throw new Error(`a cena ${i} não entra com fade linear`);
  const step = Math.floor(transition.durationFrames / 2);
  return { frame: startFrame + step, last: startFrame - 1, p: (step + 1) / (transition.durationFrames + 1) };
}

function checkDemo(): void {
  const doc = JSON.parse(readFileSync(join(packageRoot, 'examples', 'transitions-demo.json'), 'utf8')) as Doc;
  // First pass only to know the frames: validation is what resolves the scene starts.
  const probe = prepareDocument(doc);
  const edges: number[] = [];
  const middles: number[] = [];
  for (const scene of probe.scenes) {
    if (scene.transition.kind === 'cut') continue;
    edges.push(scene.startFrame - 1, scene.startFrame + scene.transition.durationFrames);
    middles.push(scene.startFrame + Math.floor(scene.transition.durationFrames / 2));
  }
  const frames = [...edges, ...middles].sort((a, b) => a - b);
  const moving = stills('transitions', doc, frames);
  const cut = stills('cuts', cutsOnly(doc), frames);
  try {
    for (const frame of edges) check(moving.hash(frame) === cut.hash(frame), `quadro ${frame} igual ao do corte seco`);
    for (const frame of middles) check(moving.hash(frame) !== cut.hash(frame), `quadro ${frame} é da transição`);
    const alone = stills('alone', doc, [middles[0]]);
    check(alone.hash(middles[0]) === moving.hash(middles[0]), `quadro ${middles[0]} pedido sozinho igual ao desenhado em sequência`);
    alone.close();
    // Scene 6 comes from a scene of the same template, with no caption on either side.
    const { frame, last, p } = middle(probe, 5);
    checkSum(`fade no quadro ${frame}`, moving.pixels(frame), cut.pixels(last), cut.pixels(frame), p);
  } finally {
    moving.close();
    cut.close();
  }
}

function prepareDocument(doc: Doc): ResolvedComposition {
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-transitions-'));
  try {
    writeFileSync(join(folder, 'document.json'), JSON.stringify(doc));
    const { composition, scratch } = prepareExample(join(folder, 'document.json'), { software: true });
    rmSync(scratch, { recursive: true, force: true });
    return composition;
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

function checkOverlay(): void {
  // Long enough for the gesture of a block to end before the middle of the fade.
  const LENGTH = 60;
  const block = (x: number, color: string) => ({ x, y: 300, width: 700, height: 900, color });
  const id = (n: number) => `f5c00002-0000-4000-8000-${String(n).padStart(12, '0')}`;
  const layer = (n: number, z: number, element: string, props: unknown) => ({ id: id(100 + n * 10 + z), element: { id: element, version: 1 }, startFrame: 0, endFrame: LENGTH, z, props });
  const scene = (n: number, layers: unknown[]) => ({
    id: id(n),
    name: `Cena ${n}`,
    kind: 'layers',
    timing: { durationFrames: LENGTH },
    ...(n > 1 ? { transition: { kind: 'fade', durationFrames: 45, curve: 'linear' } } : {}),
    layers,
  });
  const doc = {
    contract: 'clipforge.animation-document', version: 2, width: 1080, height: 1920, fps: 30, brand: 'pixel',
    scenes: [
      scene(1, [layer(1, 0, 'basic.block', block(60, '#D02040'))]),
      scene(2, [layer(2, 0, 'basic.block', block(320, '#20A0E0'))]),
      // Nothing but text: translucent edges over a transparent page.
      scene(3, [layer(3, 0, 'basic.text', { text: 'Só o texto', x: 540, y: 900 })]),
      scene(4, [layer(4, 0, 'basic.text', { text: 'Outro texto', x: 540, y: 960, color: '#20A0E0' })]),
    ],
  } as Doc;
  const moving = overlay('overlay', doc);
  const cut = overlay('overlay-cuts', cutsOnly(doc));
  try {
    const names = ['bloco opaco → bloco opaco', 'bloco → texto', 'texto → texto'];
    names.forEach((name, i) => {
      const { frame, last, p } = middle(moving.composition, i + 1);
      const [mixed, a, b] = [moving.pixels(frame), cut.pixels(last), cut.pixels(frame)];
      checkSum(`overlay ${name}, quadro ${frame}`, mixed, a, b, p);
      if (i === 0) {
        let both = 0;
        let lost = 0;
        for (let at = 3; at < mixed.length; at += 4) {
          if (a[at] !== 255 || b[at] !== 255) continue;
          both++;
          if (mixed[at] !== 255) lost++;
        }
        check(both > 100_000 && lost === 0, `overlay: onde as duas cenas são opacas (${both} px), o meio do fade continua opaco (${lost} px perderam alfa)`);
      }
      const { startFrame, transition } = moving.composition.scenes[i + 1];
      const after = startFrame + (transition.kind === 'cut' ? 0 : transition.durationFrames);
      check(moving.hash(last) === cut.hash(last) && moving.hash(after) === cut.hash(after), `overlay: quadros ${last} e ${after} iguais aos do corte seco`);
    });
  } finally {
    moving.close();
    cut.close();
  }
}

// Only the GPU is shared with a measurement; by software there is nothing to wait for.
const release = software ? () => {} : await acquireHeavyLock(process.env.CLIPFORGE_LOCK_OWNER ?? 'transitions');
try {
  checkDemo();
  checkOverlay();
} finally {
  release();
}
console.log(failures.length === 0 ? 'transições: ok' : `transições: ${failures.length} falha(s)`);
process.exitCode = failures.length === 0 ? 0 : 1;
