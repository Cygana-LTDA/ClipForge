// Validation context of the example documents: the real manifest, the shared test transcript/narration
// (fixtures/context/default.context.json) and the PLACEHOLDER assets of examples/assets. Same shape the
// golden harness (tests/golden/run.ts) builds.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { validateDocument, type ValidationContext } from '../../src/validate/document.ts';
import { exampleAssetContext } from './example-assets.ts';
import { packageRoot } from './fixtures.ts';

export function exampleContext(manifest: AnimationManifest): ValidationContext {
  const contextFile = join(packageRoot, 'fixtures', 'context', 'default.context.json');
  const raw = JSON.parse(readFileSync(contextFile, 'utf8')) as { transcriptFiles: string[]; narrations: unknown[] };
  const pixel = manifest.brands.find((brand) => brand.id === 'pixel')!;
  return {
    manifest,
    transcripts: raw.transcriptFiles.map((file) => JSON.parse(readFileSync(join(dirname(contextFile), file), 'utf8'))),
    narrations: raw.narrations as never,
    assets: exampleAssetContext(),
    fonts: pixel.fonts.map((font) => ({ file: font.file, sha256: font.sha256 })),
    tracks: [],
  };
}

export function validateExample(manifest: AnimationManifest, name: string) {
  return validateDocument(readFileSync(join(packageRoot, 'examples', name), 'utf8'), exampleContext(manifest));
}
