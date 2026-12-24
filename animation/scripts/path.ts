// The way of what walks along a line, in one picture to read on a phone, before any video render.
//
//   npm run path -- <documento.json> --layer <id|cena/camada>[=<título>] --out <trajeto.png|.jpg> [--replace]
//
// `cena/camada` counts from 0, as `npm run moments` prints: the element that makes the layers walk, or one of the layers
// it takes. Behind goes the frame of the middle of the walk. On the CPU: no GPU, no lock and no turn in the machine queue.
import { rmSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { captureFrames } from './lib/capture-frames.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { prepareExample } from './lib/example-input.ts';
import { measureAreas } from './lib/measure-areas.ts';
import { markFrames, pathHtml, walkFacts, walkPicture } from './lib/path-graph.ts';
import { checkFree, placeResult } from './lib/place-result.ts';
import { screenshotPage } from './lib/sheet.ts';

const USAGE = 'uso: npm run path -- <documento.json> --layer <id|cena/camada>[=<título>] [--layer …] --out <trajeto.png|.jpg> [--replace]';

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { layer: { type: 'string', multiple: true }, out: { type: 'string' }, replace: { type: 'boolean', default: false }, help: { type: 'boolean' } },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1 || !values.out || !values.layer) throw new ExampleError(USAGE);
  const out = resolve(values.out);
  if (!['.png', '.jpg', '.jpeg'].includes(extname(out).toLowerCase())) throw new ExampleError('--out precisa terminar em .png ou .jpg.');
  checkFree(out, values.replace);
  const prepared = prepareExample(resolve(positionals[0]), { software: true });
  try {
    const { composition } = prepared;
    const { fps } = composition;
    const pictures = values.layer.map((asked) => walkPicture(composition, asked));
    // Before the measure: the renderer wants the working folder empty.
    const file = captureFrames(prepared, [...new Set(pictures.map(({ behind }) => behind))].sort((a, b) => a - b));
    const marks = [...new Set(pictures.flatMap((picture) => markFrames(picture, fps).frames.map((frame) => picture.start + Math.round(frame))))].sort((a, b) => a - b);
    const captions = (await measureAreas(prepared, marks)).flatMap(({ frame, boxes }) => boxes.filter(({ name }) => name.startsWith('legenda')).map(({ box }) => ({ frame, box })));
    const drawn = join(prepared.scratch, `path${extname(out)}`);
    const told = pictures.map((picture) => ({ ...picture, image: pathToFileURL(file(picture.behind)).href, facts: walkFacts(picture, composition, fps, captions) }));
    await screenshotPage(prepared.browserPath, pathHtml(told, composition, fps), drawn);
    const previous = placeResult(drawn, out, values.replace);
    for (const { heading, facts } of told) console.log(`${heading}: ${facts.join(' ')}`);
    if (previous) console.log(`o anterior ficou em ${previous}`);
    console.log(out);
    return 0;
  } finally {
    rmSync(prepared.scratch, { recursive: true, force: true });
  }
});
