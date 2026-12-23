// Frames of a document side by side in one picture, before any video render.
//
//   npm run sheet -- <documento.json> --out <folha.png> [--frames 0,30,60] [--brand <id>]
//   npm run sheet -- <documento.json> --out <folha.png> --clients [--layer <id>] [--frames 90]
//
//   --frames    frames to show (default: nine spread over the piece; with --clients, the middle of the client's layer)
//   --clients   the same scene once per client of character.client, one row of frames each
//   --layer     which character.client layer changes, when the document has more than one
//   --columns   pictures per row (default 3; 2 for up to four pictures)
//   --keep      folder that also gets the full-size frames
//   --replace   keeps the sheet that is already there under another name
//
// It draws with the real renderer (profile `frame`), on the CPU: no GPU, no lock and no turn in the machine queue.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { basename, extname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { packageRoot, prepareExample, type PreparedExample } from './lib/example-input.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { checkFree, placeResult } from './lib/place-result.ts';
import { checkFrames, clientVariants, parseFrames, spreadFrames } from './lib/sheet-frames.ts';
import { writeSheet, type SheetCell } from './lib/sheet.ts';

const USAGE = 'uso: npm run sheet -- <documento.json> --out <folha.png|.jpg> [--frames 0,30,60] [--clients] [--layer <id>] [--brand <id>] [--columns <n>] [--keep <pasta>] [--replace]';

/** Captures the frames of a prepared document as PNG and returns the file of each one. */
function capture(prepared: PreparedExample, frames: readonly number[]): (frame: number) => string {
  const { base, scratch, workDir } = prepared;
  const framesDir = join(workDir, 'frames');
  const input = {
    ...base,
    profile: 'frame',
    capture: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
    plan: { workers: 1, chunkFrames: null, chunks: [] },
    frames,
    encoder: null,
    audio: null,
    output: { framesDir, frameHashesPath: join(workDir, 'frame-hashes.json') },
  };
  const inputPath = join(scratch, 'render-input.json');
  writeFileSync(inputPath, JSON.stringify(input));
  const run = spawnSync(process.execPath, [join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (run.status !== 0) throw new ExampleError(`o renderer falhou (saída ${run.status}): ${(run.stdout ?? '').trim().split('\n').pop()}\n${run.stderr ?? run.error}`);
  return (frame) => join(framesDir, `frame-${frame}.png`);
}

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      out: { type: 'string' }, frames: { type: 'string' }, brand: { type: 'string' }, clients: { type: 'boolean' }, layer: { type: 'string' },
      columns: { type: 'string' }, keep: { type: 'string' }, replace: { type: 'boolean', default: false }, help: { type: 'boolean' },
    },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1 || !values.out) throw new ExampleError(USAGE);
  const target = resolve(positionals[0]);
  const out = resolve(values.out);
  if (!['.png', '.jpg', '.jpeg'].includes(extname(out).toLowerCase())) throw new ExampleError('--out precisa terminar em .png ou .jpg.');
  checkFree(out, values.replace);
  const asked = values.frames === undefined ? null : parseFrames(values.frames);
  const columns = values.columns === undefined ? undefined : Number(values.columns);
  if (columns !== undefined && !(Number.isInteger(columns) && columns >= 1 && columns <= 6)) throw new ExampleError('--columns precisa ser um inteiro de 1 a 6.');
  if (values.layer !== undefined && !values.clients) throw new ExampleError('--layer só vale com --clients.');
  if (!existsSync(target)) throw new ExampleError(`documento não encontrado: ${target}`);

  const clients = values.clients ? clientVariants(JSON.parse(readFileSync(target, 'utf8')), values.layer) : null;
  const versions = clients ? clients.variants.map(({ who, edit }) => ({ name: who, edit })) : [{ name: '', edit: undefined }];
  const cells: SheetCell[] = [];
  const kept: PreparedExample[] = [];
  let shown: number[] = [];
  try {
    for (const { name, edit } of versions) {
      const prepared = prepareExample(target, { software: true, brand: values.brand, edit });
      kept.push(prepared);
      const { durationFrames, fps, scenes } = prepared.composition;
      const middle = () => {
        const scene = scenes[clients!.scene];
        const layer = scene.kind === 'layers' ? scene.layers[clients!.layer] : { startFrame: 0, endFrame: scene.durationFrames };
        return scene.startFrame + Math.floor((layer.startFrame + Math.min(layer.endFrame, scene.durationFrames) - 1) / 2);
      };
      const frames = (shown = asked ?? (clients ? [middle()] : spreadFrames(durationFrames)));
      checkFrames(frames, durationFrames);
      const file = capture(prepared, frames);
      for (const frame of frames) {
        const label = `quadro ${frame} · ${(frame / fps).toFixed(1).replace('.', ',')} s`;
        cells.push({ image: file(frame), label: name === '' ? label : frames.length === 1 ? name : `${name} · ${frame}` });
        if (values.keep) {
          mkdirSync(resolve(values.keep), { recursive: true });
          copyFileSync(file(frame), join(resolve(values.keep), `${name === '' ? '' : `${name}-`}frame-${frame}.png`));
        }
      }
    }
    const title = `${basename(target, '.json')}${values.brand ? ` (${values.brand})` : ''}${clients && shown.length === 1 ? ` · quadro ${shown[0]}` : ''}`;
    const drawn = join(kept[0].scratch, `sheet${extname(out)}`);
    await writeSheet(kept[0].browserPath, cells, drawn, { title, columns: columns ?? (clients && shown.length > 1 ? Math.min(shown.length, 6) : undefined) });
    const previous = placeResult(drawn, out, values.replace);
    console.log(`${cells.length} quadros em ${out}${previous ? `\no anterior ficou em ${previous}` : ''}`);
    return 0;
  } finally {
    for (const { scratch } of kept) rmSync(scratch, { recursive: true, force: true });
  }
});
