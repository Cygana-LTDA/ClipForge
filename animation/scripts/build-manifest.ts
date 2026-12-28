// Generates dist/animation.manifest.json and dist/animation.brand-guides.json
// (the per-kit brand and motion guide, `clipforge.animation-brand-guide` v1)
// from the declarations in src/.
//
// Usage: npm run build:manifest
// Fails (exit 1) when a brand font file is missing or its SHA-256 differs from
// the one declared in code, when the generated manifest does not pass the
// manifest validator, or when a brand guide references a token or template that
// does not exist (src/brand/guide.ts). Output is byte-for-byte deterministic.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildBrandGuides, serializeBrandGuides } from '../src/brand/guide.ts';
import { brandGuideSources } from '../src/brand/guides.ts';
import { brands } from '../src/brand/index.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { buildManifest, serializeManifest } from '../src/manifest/build.ts';
import { validateManifestText } from '../src/manifest/validate-manifest.ts';
import { RUNTIME_CONTRACT_VERSION } from '../src/runtime/contract.ts';
import { writeSourceStamp } from './lib/source-stamp.ts';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = resolve(packageRoot, '..');

export function generateManifestText(): string {
  const pkg = JSON.parse(readFileSync(join(packageRoot, 'package.json'), 'utf8'));
  const problems: string[] = [];
  for (const brand of brands) {
    for (const font of brand.fonts) {
      let actual: string;
      try {
        actual = createHash('sha256').update(readFileSync(join(repoRoot, font.file))).digest('hex');
      } catch {
        problems.push(`${brand.id}/${font.token}: arquivo de fonte ausente: ${font.file}`);
        continue;
      }
      if (actual !== font.sha256.toLowerCase()) {
        problems.push(`${brand.id}/${font.token}: sha256 de ${font.file} é ${actual}, o código declara ${font.sha256}`);
      }
    }
  }
  if (problems.length > 0) throw new Error(`Fontes das marcas inválidas:\n  ${problems.join('\n  ')}`);

  const manifest = buildManifest({
    packageName: pkg.name,
    packageVersion: pkg.version,
    runtimeContractVersion: RUNTIME_CONTRACT_VERSION,
    brands,
    templates: templateEntries,
    elements: elementEntries,
  });
  const text = serializeManifest(manifest);
  const result = validateManifestText(text);
  if (!result.valid) {
    const lines = result.issues.map((i) => `${i.code} ${i.path}: ${i.message}`);
    throw new Error(`O manifesto gerado é inválido:\n  ${lines.join('\n  ')}`);
  }
  return text;
}

/**
 * The brand guides, with every token value resolved from the brand code. Kept
 * out of the manifest contract on purpose: the guide is prose for authors, and
 * the manifest bytes (and every revision's manifestSha256) stay unchanged.
 */
export function generateBrandGuidesText(): string {
  return serializeBrandGuides(buildBrandGuides(brands, brandGuideSources, templateEntries));
}

function main(): void {
  const text = generateManifestText();
  const guides = generateBrandGuidesText();
  const out = join(packageRoot, 'dist', 'animation.manifest.json');
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, text);
  writeFileSync(join(packageRoot, 'dist', 'animation.brand-guides.json'), guides);
  writeSourceStamp(packageRoot, 'manifest');
  const sha = createHash('sha256').update(text).digest('hex');
  console.log(`dist/animation.manifest.json  sha256 ${sha}`);
  console.log(`dist/animation.brand-guides.json  sha256 ${createHash('sha256').update(guides).digest('hex')}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch (error) {
    console.error((error as Error).message);
    process.exitCode = 1;
  }
}
