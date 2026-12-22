// Validation context of the example documents: the real manifest, the shared test transcript/narration
// (fixtures/context/default.context.json) and the PLACEHOLDER assets of examples/assets. Same shape the
// golden harness (tests/golden/run.ts) builds. An example that needs words of its own brings its synthetic
// transcript in examples/transcripts/: written by hand, never a recording.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { validateDocument, type ValidationContext } from '../../src/validate/document.ts';
import { exampleAssetContext } from './example-assets.ts';
import { packageRoot } from './fixtures.ts';

interface ExampleNarration {
  narrationRevisionId: string;
  transcript: ValidationContext['transcripts'][number];
}

function exampleNarrations(): ExampleNarration[] {
  const folder = join(packageRoot, 'examples', 'transcripts');
  return readdirSync(folder).sort().map((file) => JSON.parse(readFileSync(join(folder, file), 'utf8')));
}

export function exampleContext(manifest: AnimationManifest): ValidationContext {
  const contextFile = join(packageRoot, 'fixtures', 'context', 'default.context.json');
  const raw = JSON.parse(readFileSync(contextFile, 'utf8')) as { transcriptFiles: string[]; narrations: unknown[] };
  const own = exampleNarrations();
  return {
    manifest,
    transcripts: [...raw.transcriptFiles.map((file) => JSON.parse(readFileSync(join(dirname(contextFile), file), 'utf8'))), ...own.map((item) => item.transcript)],
    narrations: [
      ...(raw.narrations as ValidationContext['narrations']),
      ...own.map(({ narrationRevisionId, transcript }) => ({ narrationRevisionId, transcriptRevisionId: transcript.transcriptRevisionId, durationSeconds: transcript.durationSeconds })),
    ],
    assets: exampleAssetContext(),
    // An example may use any brand: every font of every kit, as the API finds them on disk.
    fonts: manifest.brands.flatMap((brand) => brand.fonts.map((font) => ({ file: font.file, sha256: font.sha256 }))),
    tracks: [],
  };
}

export function validateExample(manifest: AnimationManifest, name: string) {
  return validateDocument(readFileSync(join(packageRoot, 'examples', name), 'utf8'), exampleContext(manifest));
}
