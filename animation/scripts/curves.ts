// How a layer moves: where it is and how fast, over time, in one picture to read on a phone.
//
//   npm run curves -- <documento.json> --layer <id|cena/camada>[=<título>] --out <gráfico.png|.jpg> [--replace]
//
// `cena/camada` counts from 0, as `npm run moments` prints. `--layer` again puts another layer below, on the same scale:
// the same movement with and without rhythm, for example. On the CPU: no GPU, no lock and no turn in the machine queue.
import { rmSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { graphHtml, layerGraph } from './lib/curve-graph.ts';
import { generateManifestText } from './build-manifest.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { prepareExample } from './lib/example-input.ts';
import { checkFree, placeResult } from './lib/place-result.ts';
import { screenshotPage } from './lib/sheet.ts';

const USAGE = 'uso: npm run curves -- <documento.json> --layer <id|cena/camada>[=<título>] [--layer …] --out <gráfico.png|.jpg> [--replace]';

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
    const manifest = JSON.parse(generateManifestText());
    const graphs = values.layer.map((asked) => layerGraph(prepared.composition, manifest, asked));
    const drawn = join(prepared.scratch, `curves${extname(out)}`);
    await screenshotPage(prepared.browserPath, graphHtml(graphs, manifest, prepared.composition.fps), drawn);
    const previous = placeResult(drawn, out, values.replace);
    if (previous) console.log(`o anterior ficou em ${previous}`);
    console.log(out);
    return 0;
  } finally {
    rmSync(prepared.scratch, { recursive: true, force: true });
  }
});
