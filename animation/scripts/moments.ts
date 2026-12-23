// When each thing of a document happens, and the room it takes on the frame.
//
//   npm run moments -- <documento.json> [--areas] [--frames 0,30,60] [--json <arquivo.json>]
//
// The list has the frame of every scene, phrase, state of a character and prop that names a word or a frame: what to put
// in `--frames` of `npm run sheet`, and where a gesture falls in the speech. `--areas` opens the page and adds, for each
// text, object and character, the box that holds it over those frames (`--frames` chooses others), so a caption can be
// placed without trying. `--json` writes the same data to a file.
import { rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { ExampleError, runTool } from './lib/example-error.ts';
import { prepareExample } from './lib/example-input.ts';
import { measureAreas } from './lib/measure-areas.ts';
import { areasOf, momentsOf, type Area } from './lib/moments.ts';
import { checkFree } from './lib/place-result.ts';
import { checkFrames, parseFrames } from './lib/sheet-frames.ts';

const USAGE = 'uso: npm run moments -- <documento.json> [--areas] [--frames 0,30,60] [--json <arquivo.json>]';

const seconds = (frame: number, fps: number) => (frame / fps).toFixed(2).replace('.', ',');

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { areas: { type: 'boolean', default: false }, frames: { type: 'string' }, json: { type: 'string' }, help: { type: 'boolean' } },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1) throw new ExampleError(USAGE);
  if (values.frames !== undefined && !values.areas) throw new ExampleError('--frames só vale com --areas.');
  if (values.json) checkFree(resolve(values.json), false);
  const prepared = prepareExample(resolve(positionals[0]), { software: true });
  try {
    const { composition } = prepared;
    const { durationFrames, fps } = composition;
    const moments = momentsOf(composition);
    for (const { frame, end, kind, scene, layer, text } of moments) {
      const place = scene === undefined ? '' : ` [cena ${scene}${layer === undefined ? '' : `, camada ${layer}`}]`;
      console.log(`${String(frame).padStart(5)}${end === undefined ? '      ' : `-${String(end).padEnd(5)}`} ${seconds(frame, fps).padStart(6)} s  ${kind.padEnd(6)} ${text}${place}`);
    }
    let areas: Area[] | undefined;
    if (values.areas) {
      const inside = [...new Set(moments.flatMap(({ frame, end, kind }) => (kind === 'frase' ? [frame, Math.floor((frame + end!) / 2)] : [frame])).concat(durationFrames - 1))].filter((frame) => frame >= 0 && frame < durationFrames).sort((a, b) => a - b);
      const frames = values.frames === undefined ? inside : parseFrames(values.frames);
      checkFrames(frames, durationFrames);
      areas = areasOf(await measureAreas(prepared, frames));
      console.log(`\nÁreas em ${frames.length} quadro(s): ${frames.join(', ')}`);
      for (const { name, scene, layer, left, top, right, bottom, frames: seen } of areas) {
        const [x0, y0, x1, y1] = [left, top, right, bottom].map(Math.round);
        console.log(`  x ${x0}–${x1}  y ${y0}–${y1}  ${name} [cena ${scene}${layer === null ? '' : `, camada ${layer}`}], em ${seen.length} quadro(s)`);
      }
    }
    if (values.json) {
      writeFileSync(resolve(values.json), JSON.stringify({ durationFrames, fps, moments, ...(areas ? { areas } : {}) }, null, 2) + '\n');
      console.log(`\n${resolve(values.json)}`);
    }
    return 0;
  } finally {
    rmSync(prepared.scratch, { recursive: true, force: true });
  }
});
