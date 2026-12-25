/**
 * Assembles `animation.manifest.json` from the declarations in code.
 *
 * Determinism: the output depends only on the declarations and the package
 * version. Lists are sorted (brands by id, entries by id then version) and keys
 * are written in a fixed order, so two builds of the same commit produce the
 * same bytes and the same manifestSha256.
 */

import type { Brand } from '../brand/types.ts';
import type { AnimationManifest, CatalogEntry, EntryFormat, ItemSchema, ManifestBrand, PropChange, PropSchema } from './types.ts';
import { MANIFEST_CONTRACT, MANIFEST_VERSION } from './types.ts';

export interface BuildManifestInput {
  packageName: string;
  packageVersion: string;
  runtimeContractVersion: number;
  brands: readonly Brand[];
  templates: readonly CatalogEntry[];
  elements: readonly CatalogEntry[];
}

const PROP_KEY_ORDER = [
  'type',
  'required',
  'default',
  'label',
  'description',
  'minChars',
  'maxChars',
  'maxLines',
  'maxKeywords',
  'min',
  'max',
  'along',
  'values',
  'brandSurface',
  'kinds',
  'of',
  'fields',
];

function orderedProp(schema: PropSchema | ItemSchema | PropChange): Record<string, unknown> {
  const source = schema as Record<string, unknown>;
  const out: Record<string, unknown> = {};
  for (const key of PROP_KEY_ORDER) {
    if (source[key] === undefined) continue;
    if (key === 'of') out.of = orderedProp(source.of as ItemSchema);
    else if (key === 'fields') out.fields = orderedProps(source.fields as Record<string, PropSchema>);
    else out[key] = source[key];
  }
  const unknown = Object.keys(source).filter((k) => !PROP_KEY_ORDER.includes(k));
  if (unknown.length > 0) throw new Error(`buildManifest: unknown prop schema keys ${unknown.join(', ')}`);
  return out;
}

// Props keep declaration order: it is the order the Studio shows the form in.
function orderedProps(props: Record<string, PropSchema | PropChange>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [name, schema] of Object.entries(props)) out[name] = orderedProp(schema);
  return out;
}

function orderedEntry(entry: CatalogEntry): CatalogEntry {
  return {
    id: entry.id,
    version: entry.version,
    name: entry.name,
    description: entry.description,
    category: entry.category,
    ...(entry.owner ? { owner: entry.owner } : {}),
    durationRule: { ...entry.durationRule },
    constraints: {
      sizes: entry.constraints.sizes.map((s) => ({ width: s.width, height: s.height })),
      alpha: entry.constraints.alpha,
      requiresGpu: entry.constraints.requiresGpu,
      // Written only when true, so the entries without it keep their bytes.
      ...(entry.constraints.perspective ? { perspective: true } : {}),
    },
    props: orderedProps(entry.props) as Record<string, PropSchema>,
    // Written only when there is one, so the entries of the vertical keep their bytes.
    ...(entry.formats?.horizontal ? { formats: { horizontal: orderedFormat(entry.formats.horizontal) } } : {}),
  };
}

function orderedFormat({ durationRule, props }: EntryFormat): EntryFormat {
  return {
    ...(durationRule ? { durationRule: { ...durationRule } } : {}),
    ...(props ? { props: orderedProps(props) as Record<string, PropChange> } : {}),
  };
}

function orderedBrand(brand: Brand): ManifestBrand {
  // Base tokens first, then the rest alphabetically.
  const base = ['bg', 'fg', 'accent', 'muted'];
  const tokens = [...base.filter((t) => t in brand.colors), ...Object.keys(brand.colors).filter((t) => !base.includes(t)).sort()];
  const colors: Record<string, string> = {};
  for (const token of tokens) colors[token] = brand.colors[token].toUpperCase();
  return {
    id: brand.id,
    name: brand.name,
    colors,
    // Only contract fields: the license and motion tokens stay in code.
    fonts: brand.fonts.map((font) => ({
      token: font.token,
      family: font.family,
      file: font.file,
      sha256: font.sha256.toLowerCase(),
      weight: { min: font.weight.min, max: font.weight.max },
      style: font.style,
    })),
    surfaces: Object.keys(brand.surfaces),
  };
}

function byIdVersion(a: CatalogEntry, b: CatalogEntry): number {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : a.version - b.version;
}

export function buildManifest(input: BuildManifestInput): AnimationManifest {
  return {
    contract: MANIFEST_CONTRACT,
    version: MANIFEST_VERSION,
    package: { name: input.packageName, version: input.packageVersion },
    runtime: { contractVersion: input.runtimeContractVersion },
    brands: [...input.brands].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0)).map(orderedBrand),
    templates: [...input.templates].sort(byIdVersion).map(orderedEntry),
    elements: [...input.elements].sort(byIdVersion).map(orderedEntry),
  };
}

/** Serialization used for the file (2-space indent, LF, trailing newline). */
export function serializeManifest(manifest: AnimationManifest): string {
  return `${JSON.stringify(manifest, null, 2)}\n`;
}
