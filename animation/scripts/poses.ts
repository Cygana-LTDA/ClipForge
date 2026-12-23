// Every state of a character of the engine in one picture: facing each side, and the silhouette.
//
//   npm run poses -- <personagem> --out <folha.png|.jpg> [--replace]
//   npm run poses            lists the characters
//
// It draws with the real renderer, on the CPU, like `npm run sheet`. The silhouette is what stays equal on a white and on
// a black ground, so nothing of the figure is lost in it, whatever its colors.
import { rmSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { captureFrames } from './lib/capture-frames.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { packageRoot, prepareExample } from './lib/example-input.ts';
import { checkFree, placeResult } from './lib/place-result.ts';
import { FIGURES, NARRATED, posesOf } from './lib/poses.ts';
import { writeSheet } from './lib/sheet.ts';

const USAGE = `uso: npm run poses -- <personagem> --out <folha.png|.jpg> [--replace]\npersonagens: ${FIGURES.join(', ')}`;

runTool(async () => {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: { out: { type: 'string' }, replace: { type: 'boolean', default: false }, help: { type: 'boolean' } } });
  if (values.help || positionals.length === 0) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1 || !values.out) throw new ExampleError(USAGE);
  const [who] = positionals;
  const out = resolve(values.out);
  if (!['.png', '.jpg', '.jpeg'].includes(extname(out).toLowerCase())) throw new ExampleError('--out precisa terminar em .png ou .jpg.');
  const { brand, poses } = posesOf(who, '#FFFFFF');
  checkFree(out, values.replace);
  const on = (ground: '#FFFFFF' | '#000000') =>
    prepareExample(join(packageRoot, 'examples', NARRATED), { software: true, brand, edit: (document) => ({ ...document, scenes: posesOf(who, ground).scenes }) });
  const [white, black] = [on('#FFFFFF'), on('#000000')];
  try {
    const onWhite = captureFrames(white, poses.flatMap(({ right, left }) => [right, left]));
    const onBlack = captureFrames(black, poses.map(({ right }) => right));
    const cells = poses.flatMap(({ label, right, left }) => [
      { image: onWhite(right), label },
      { image: onWhite(left), label: `${label}, para a esquerda` },
      { image: onWhite(right), onBlack: onBlack(right), label: `${label}, silhueta` },
    ]);
    const drawn = join(white.scratch, `poses${extname(out)}`);
    await writeSheet(white.browserPath, cells, drawn, { title: who, columns: 3 });
    const previous = placeResult(drawn, out, values.replace);
    console.log(`${poses.length} estados em ${out}${previous ? `\no anterior ficou em ${previous}` : ''}`);
    return 0;
  } finally {
    for (const { scratch } of [white, black]) rmSync(scratch, { recursive: true, force: true });
  }
});
