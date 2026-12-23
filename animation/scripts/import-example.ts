// Saves an example of the repository in a project of a running ClipForge, with its images, videos and Lottie files.
//
//   npm run import:example -- examples/<name>.json [--project <id> | --name <name>] [--api http://127.0.0.1:5187]
//
// Without `--project` it creates one. It only adds: assets with the same bytes are reused, and the revision is a new
// one. Examples with narration or music are refused, because those exist only in the test data.
// Exit code: 0 saved, 2 for a problem (the message of the API is printed).
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { buildExampleVideo, exampleAssets, exampleImagePath } from '../tests/helpers/example-assets.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { importExample } from './lib/import-example.ts';

const USAGE = 'uso: npm run import:example -- <documento.json> [--project <id> | --name <nome>] [--api http://127.0.0.1:5187]';

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { project: { type: 'string' }, name: { type: 'string' }, api: { type: 'string', default: 'http://127.0.0.1:5187' }, help: { type: 'boolean' } },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1 || (values.project && values.name)) throw new ExampleError(USAGE);
  const target = resolve(positionals[0]);
  let documentText;
  try {
    documentText = readFileSync(target, 'utf8');
    JSON.parse(documentText);
  } catch (error) {
    throw new ExampleError(`não foi possível ler ${target}: ${(error as Error).message}`);
  }
  const scratch = mkdtempSync(join(tmpdir(), 'clipforge-import-'));
  try {
    const files = exampleAssets()
      .filter((asset) => documentText.toLowerCase().includes(asset.assetId.toLowerCase()))
      .map((asset) => ({
        assetId: asset.assetId,
        fileName: asset.file,
        read: () => {
          const path = asset.kind === 'video' ? buildExampleVideo(scratch) : exampleImagePath(asset);
          if (!path) throw new ExampleError('o exemplo usa o vídeo placeholder e o FFmpeg não gerou o arquivo (FFmpeg no PATH?).');
          return readFileSync(path);
        },
      }));
    const saved = await importExample({ api: values.api, documentText, files, project: values.project ? { id: values.project } : { name: values.name ?? `Exemplo ${basename(target, '.json')}` } });
    for (const { fileName, from, to } of saved.assets) console.log(`${fileName}: ${from} -> ${to}`);
    for (const warning of saved.warnings) console.log(warning);
    console.log(`projeto ${saved.projectId}, revisão ${saved.revisionNumber} (${saved.revisionId})`);
    return 0;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
});
