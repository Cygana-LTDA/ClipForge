// Frames of a document side by side in one picture, before any video render.
//
//   npm run sheet -- <documento.json> --out <folha.png> [--frames 0,30,60] [--brand <id>]
//
//   --frames    frames to show (default: nine spread over the piece)
//   --seeds     variation sheet: one row for each seed of the motion.pattern layers (1,2,3,4,5,6), at three moments
//   --columns   pictures per row (default 3; 2 for up to four pictures)
//   --keep      folder that also gets the full-size frames
//   --replace   keeps the sheet that is already there under another name
//
// It draws with the real renderer (profile `frame`), on the CPU: no GPU, no lock and no turn in the machine queue.
import { copyFileSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { basename, extname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { captureFrames } from './lib/capture-frames.ts';
import { prepareExample } from './lib/example-input.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { checkFree, placeResult } from './lib/place-result.ts';
import { parseSeeds, patternMoments, withSeed } from './lib/seeds.ts';
import { checkFrames, parseFrames, spreadFrames } from './lib/sheet-frames.ts';
import { writeSheet } from './lib/sheet.ts';

const USAGE = 'uso: npm run sheet -- <documento.json> --out <folha.png|.jpg> [--frames 0,30,60] [--seeds 1,2,3] [--brand <id>] [--columns <n>] [--keep <pasta>] [--replace]';

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      out: { type: 'string' }, frames: { type: 'string' }, seeds: { type: 'string' }, brand: { type: 'string' },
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
  const seeds = values.seeds === undefined ? [undefined] : parseSeeds(values.seeds);
  if (columns !== undefined && !(Number.isInteger(columns) && columns >= 1 && columns <= 6)) throw new ExampleError('--columns precisa ser um inteiro de 1 a 6.');
  if (!existsSync(target)) throw new ExampleError(`documento não encontrado: ${target}`);

  const scratches: string[] = [];
  try {
    const cells: { image: string; label: string }[] = [];
    let last: ReturnType<typeof prepareExample> | undefined;
    let shown = 0;
    for (const seed of seeds) {
      const prepared = prepareExample(target, { software: true, brand: values.brand, ...(seed !== undefined && { edit: (document) => withSeed(document, seed) }) });
      last = prepared;
      scratches.push(prepared.scratch);
      const { durationFrames, fps } = prepared.composition;
      const frames = asked ?? (seed === undefined ? spreadFrames(durationFrames) : patternMoments(prepared.composition));
      shown = frames.length;
      checkFrames(frames, durationFrames);
      const file = captureFrames(prepared, frames);
      if (values.keep) {
        const folder = resolve(values.keep);
        mkdirSync(folder, { recursive: true });
        for (const frame of frames) copyFileSync(file(frame), join(folder, `${seed === undefined ? '' : `seed-${seed}-`}frame-${frame}.png`));
      }
      cells.push(...frames.map((frame) => ({ image: file(frame), label: `${seed === undefined ? `quadro ${frame}` : `semente ${seed}`} · ${(frame / fps).toFixed(1).replace('.', ',')} s` })));
    }
    if (!last) throw new ExampleError(USAGE);
    const title = `${basename(target, '.json')}${values.brand ? ` (${values.brand})` : ''}`;
    const drawn = join(last.scratch, `sheet${extname(out)}`);
    // One seed per row, unless asked otherwise.
    const perRow = columns ?? (values.seeds === undefined ? undefined : Math.min(shown, 6));
    await writeSheet(last.browserPath, cells, drawn, { title, columns: perRow, frame: last.composition, dark: values.seeds !== undefined });
    const previous = placeResult(drawn, out, values.replace);
    console.log(`${cells.length} quadros em ${out}${previous ? `\no anterior ficou em ${previous}` : ''}`);
    return 0;
  } finally {
    for (const scratch of scratches) rmSync(scratch, { recursive: true, force: true });
  }
});
