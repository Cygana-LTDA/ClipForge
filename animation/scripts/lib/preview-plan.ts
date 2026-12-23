// Which example shows each entry of the catalogue, and the stamp that says when its picture is old (scripts/preview.ts).
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, posix } from 'node:path';
import { buildSync } from 'esbuild';
import { elementEntries, templateEntries } from '../../src/catalog/entries.ts';
import { entryKey, type CatalogEntry } from '../../src/manifest/types.ts';
import { packageRoot } from './example-input.ts';

/** Bump it when this tool draws or crops in another way: every picture is then made again. */
const PREVIEW_VERSION = 1;
/** The scene made to show parts looks better than a piece that happens to use them, so it is searched first. */
export const PARTS_EXAMPLE = 'parts-demo.json';

interface ExampleLayer {
  id: string;
  element: { id: string; version: number };
  startFrame: number;
  endFrame: number;
}

export interface ExampleScene {
  id: string;
  template?: { id: string; version: number };
  layers?: ExampleLayer[];
}

export interface ExampleDocument {
  brand: string;
  scenes: ExampleScene[];
}

export interface Place {
  file: string;
  scene: number;
  /** Absent when the entry is a template, which is the whole scene. */
  layer?: number;
  /** The version the example uses. When it is not the one asked, the document is changed before it is drawn. */
  version: number;
}

export interface PreviewItem {
  key: string;
  entry: CatalogEntry;
  kind: 'template' | 'element';
  stamp: string;
  place?: Place;
}

export function readExamples(): Map<string, ExampleDocument> {
  const folder = join(packageRoot, 'examples');
  const names = readdirSync(folder).filter((name) => name.endsWith('.json')).sort((a, b) => Number(b === PARTS_EXAMPLE) - Number(a === PARTS_EXAMPLE) || (a < b ? -1 : 1));
  return new Map(names.map((name) => [name, JSON.parse(readFileSync(join(folder, name), 'utf8')) as ExampleDocument]));
}

/** Where the entry is used: its own version first, else the nearest one before it, else the nearest after. */
export function placeOf(id: string, version: number, examples: ReadonlyMap<string, ExampleDocument>): Place | undefined {
  const found: Place[] = [];
  for (const [file, { scenes }] of examples) {
    scenes.forEach((scene, s) => {
      if (scene.template?.id === id) found.push({ file, scene: s, version: scene.template.version });
      scene.layers?.forEach((layer, l) => {
        if (layer.element.id === id) found.push({ file, scene: s, layer: l, version: layer.element.version });
      });
    });
  }
  const distance = (at: number) => (at <= version ? version - at : 1000 + at - version);
  return found.reduce<Place | undefined>((best, place) => (best && distance(best.version) <= distance(place.version) ? best : place), undefined);
}

/** {entry key: file of the component, from src/}: read from the registry, which Node cannot import (it has JSX). */
export function componentFiles(registry: string): Map<string, string> {
  const files = new Map<string, string>();
  for (const [, names, file] of registry.matchAll(/^import \{([^}]+)\} from '([^']+)';/gm)) for (const name of names.split(',')) files.set(name.replace(/^\s*type\s/, '').trim(), posix.join('src/catalog', file));
  return new Map([...registry.matchAll(/^\s*\[(\w+), (\w+)\],/gm)].flatMap(([, entry, component]) => (files.has(component) ? [[entry, files.get(component)!] as const] : [])));
}

/** {component file: every file of this package it ends up using}, from the bundler itself. */
function closures(files: readonly string[]): Map<string, string[]> {
  const { metafile } = buildSync({ absWorkingDir: packageRoot, entryPoints: [...files], bundle: true, write: false, metafile: true, outdir: 'nowhere', format: 'esm', platform: 'browser', jsx: 'automatic', logLevel: 'silent' });
  return new Map(Object.values(metafile.outputs).flatMap((output) => (output.entryPoint ? [[output.entryPoint, Object.keys(output.inputs).filter((input) => !input.includes('node_modules')).sort()] as const] : [])));
}

/** Every entry, with its place and its stamp: what is declared, the code that draws it and the example that shows it. */
export async function previewItems(): Promise<PreviewItem[]> {
  const examples = readExamples();
  const registry = readFileSync(join(packageRoot, 'src', 'catalog', 'components.ts'), 'utf8');
  const byVariable = componentFiles(registry);
  // The registry pairs a variable of a manifest with a component; the variable's value says which entry it is.
  const variables = new Map<string, string>();
  for (const [, names, file] of registry.matchAll(/^import \{([^}]+)\} from '([^']+)';/gm)) {
    const wanted = names.split(',').map((name) => name.trim()).filter((name) => byVariable.has(name));
    if (wanted.length === 0) continue;
    const module = (await import(new URL(`../../src/catalog/${file}`, import.meta.url).href)) as Record<string, CatalogEntry>;
    for (const name of wanted) variables.set(entryKey(module[name].id, module[name].version), byVariable.get(name)!);
  }
  const code = closures([...new Set(variables.values())]);
  const digests = new Map<string, string>();
  const digest = (file: string) => {
    if (!digests.has(file)) digests.set(file, createHash('sha256').update(readFileSync(join(packageRoot, file), 'utf8').replace(/\r\n/g, '\n')).digest('hex'));
    return digests.get(file)!;
  };
  const item = (entry: CatalogEntry, kind: PreviewItem['kind']): PreviewItem => {
    const key = entryKey(entry.id, entry.version);
    const place = placeOf(entry.id, entry.version, examples);
    const sources = code.get(variables.get(key) ?? '') ?? [];
    const hash = createHash('sha256').update(JSON.stringify([PREVIEW_VERSION, key, entry.props, place ?? null, sources.map(digest)]));
    if (place) hash.update(JSON.stringify([examples.get(place.file)!.brand, examples.get(place.file)!.scenes[place.scene]]));
    return { key, entry, kind, stamp: hash.digest('hex').slice(0, 24), ...(place ? { place } : {}) };
  };
  return [...templateEntries.map((entry) => item(entry, 'template')), ...elementEntries.map((entry) => item(entry, 'element'))];
}

/** The example with the entry in the version asked: only that scene's use of it changes. */
export function atVersion(document: any, { scene, layer }: Place, version: number): any {
  const copy = structuredClone(document);
  const at = copy.scenes[scene];
  (layer === undefined ? at.template : at.layers[layer].element).version = version;
  return copy;
}

export const exampleFile = (name: string) => join(dirname(join(packageRoot, 'package.json')), 'examples', name);
