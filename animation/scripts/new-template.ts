// Scaffold of a new template or element of the animation engine.
//
//   npm run new -- template <family>.<name>     e.g.  npm run new -- template weather.scene
//   npm run new -- element  <group>.<name>      e.g.  npm run new -- element  label.pulse-tag
//   options: --dry-run (lists what would change), --root <dir> (another copy of the animation/ package; the tests use it)
//
// What it writes (all relative to animation/):
//   src/<templates|elements>/<family>/<name>/{manifest.ts, <Component>.tsx, logic.ts}   the entry and the component
//   tests/<family>-<name>.test.ts                                                       pure logic + render purity + example
//   examples/<family>-<name>-demo.json                                                  document that exercises it
// and registers it, by inserting a line above the `scaffold:*` marker lines of:
//   src/catalog/entries.ts, src/catalog/components.ts, tests/golden/run.ts (suite) and, for a template, the id list
//   of tests/manifest.test.ts.
//
// Safety: it plans every file and edit in memory first and writes nothing if any check fails (invalid id, an id or
// file that already exists, a missing marker). It never overwrites a file, and the guide that tells what to do next
// is skills/clipforge-animation-engine/references/new-template.md.
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export type Kind = 'template' | 'element';

export class ScaffoldError extends Error {}

/** Two lowercase segments, each starting with a letter (they become identifiers), hyphens inside a segment. */
const ID_PATTERN = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;

export interface PlannedFile {
  /** Path relative to the package root, with `/`. */
  path: string;
  content: string;
}

export interface PlannedEdit {
  path: string;
  /** The text with the new lines inserted above the marker (line endings of the file kept). */
  content: string;
  summary: string;
}

export interface Plan {
  files: PlannedFile[];
  edits: PlannedEdit[];
  /** Edits that could not be applied safely: the text to tell the author to do by hand. */
  manual: string[];
  names: Names;
}

export interface Names {
  id: string;
  family: string;
  name: string;
  slug: string;
  component: string;
  entryVar: string;
  propsType: string;
  folder: string;
  title: string;
}

const pascal = (segment: string) =>
  segment
    .split('-')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join('');

const camel = (value: string) => value.charAt(0).toLowerCase() + value.slice(1);

/** A readable pt-BR-agnostic title from the id ("weather.scene" -> "Weather scene"), to be rewritten by the author. */
function titleOf(family: string, name: string): string {
  const words = `${family} ${name}`.replace(/-/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function validateId(id: string): void {
  if (!ID_PATTERN.test(id)) {
    throw new ScaffoldError(`id inválido "${id}": use <grupo>.<nome> em minúsculas (letras, números e hífen; cada parte começa com letra), por exemplo weather.scene ou label.pulse-tag.`);
  }
}

function listFiles(dir: string, suffix: string): string[] {
  if (!existsSync(dir)) return [];
  const out: string[] = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) out.push(...listFiles(full, suffix));
    else if (full.endsWith(suffix)) out.push(full);
  }
  return out;
}

/** Ids already declared by a manifest in the package (any version, templates and elements). */
function declaredIds(root: string): Set<string> {
  const ids = new Set<string>();
  for (const dir of ['src/templates', 'src/elements']) {
    for (const file of listFiles(join(root, dir), '.ts')) {
      for (const match of readFileSync(file, 'utf8').matchAll(/^\s*id:\s*'([a-z0-9.-]+)'/gm)) ids.add(match[1]);
    }
  }
  return ids;
}

export function namesFor(kind: Kind, id: string, existingComponents: ReadonlySet<string>, existingVars: ReadonlySet<string>): Names {
  validateId(id);
  const [family, name] = id.split('.');
  // `keyword-pill.scene` -> KeywordPill, `story.countdown` -> Countdown (the name), and the family prefixes the
  // name only when the short one is taken (`maps.compare` -> MapsCompare is not needed unless Compare exists).
  const candidates = name === 'scene' ? [pascal(family)] : [pascal(name), pascal(family) + pascal(name)];
  const component = candidates.find((candidate) => !existingComponents.has(candidate) && !existingVars.has(`${camel(candidate)}Entry`));
  if (!component) throw new ScaffoldError(`os nomes de componente ${candidates.join(' e ')} já existem no catálogo; escolha outro nome para o id.`);
  return {
    id,
    family,
    name,
    slug: `${family}-${name}`,
    component,
    entryVar: `${camel(component)}Entry`,
    propsType: `${component}Props`,
    folder: `src/${kind === 'template' ? 'templates' : 'elements'}/${family}/${name}`,
    title: titleOf(family, name),
  };
}

/** Identifiers already imported by the catalog files (the scaffold refuses a clash instead of renaming silently). */
function catalogIdentifiers(root: string): { components: Set<string>; vars: Set<string> } {
  const components = new Set<string>();
  const vars = new Set<string>();
  const file = join(root, 'src/catalog/components.ts');
  if (!existsSync(file)) return { components, vars };
  for (const match of readFileSync(file, 'utf8').matchAll(/import\s*\{([^}]+)\}\s*from/g)) {
    for (const part of match[1].split(',')) {
      const identifier = part.trim().split(/\s+as\s+/).pop()!.trim();
      if (!identifier || identifier.startsWith('type ')) continue;
      (identifier.endsWith('Entry') || identifier.endsWith('EntryV2') ? vars : components).add(identifier);
    }
  }
  return { components, vars };
}

/** Inserts `lines` above the first line that holds `// scaffold:<marker>`, indented like that line. Null: marker absent. */
export function insertAboveMarker(text: string, marker: string, lines: readonly string[]): string | null {
  const eol = text.includes('\r\n') ? '\r\n' : '\n';
  const parts = text.split(/\r?\n/);
  const index = parts.findIndex((line) => line.includes(`// scaffold:${marker}`));
  if (index < 0) return null;
  const indent = /^[ \t]*/.exec(parts[index])![0];
  parts.splice(index, 0, ...lines.map((line) => indent + line));
  return parts.join(eol);
}

/** Template ids of the expected list in tests/manifest.test.ts, kept sorted like the manifest (plain `<` compare). */
export function insertManifestTestId(text: string, entryKey: string): string | null {
  const eol = text.includes('\r\n') ? '\r\n' : '\n';
  const parts = text.split(/\r?\n/);
  const start = parts.findIndex((line) => line.includes('manifest.templates.map('));
  if (start < 0) return null;
  const open = parts.findIndex((line, index) => index > start && line.trim() === '[');
  const close = parts.findIndex((line, index) => index > open && line.trim() === '],');
  if (open < 0 || close < 0) return null;
  const items = parts.slice(open + 1, close);
  if (!items.every((line) => /^\s+'[^']+@\d+',$/.test(line))) return null;
  const indent = /^\s*/.exec(items[0] ?? parts[open])![0];
  const keys = items.map((line) => /'([^']+)'/.exec(line)![1]);
  const byIdThenVersion = (a: string, b: string) => {
    const [idA, versionA] = a.split('@');
    const [idB, versionB] = b.split('@');
    return idA < idB ? -1 : idA > idB ? 1 : Number(versionA) - Number(versionB);
  };
  const merged = [...keys, entryKey].sort(byIdThenVersion);
  parts.splice(open + 1, items.length, ...merged.map((key) => `${indent}'${key}',`));
  return parts.join(eol);
}

export function planScaffold(kind: Kind, id: string, root: string): Plan {
  validateId(id);
  const taken = declaredIds(root);
  if (taken.has(id)) {
    throw new ScaffoldError(`o id ${id} já existe no catálogo. Para mudar o visual, crie a versão 2 do mesmo id (references/new-template.md, "Versões"); para um template novo, escolha outro id.`);
  }
  const { components, vars } = catalogIdentifiers(root);
  const names = namesFor(kind, id, components, vars);
  const files = kind === 'template' ? templateFiles(names) : elementFiles(names);
  const existing = files.filter((file) => existsSync(join(root, file.path)));
  if (existing.length > 0) throw new ScaffoldError(`não sobrescrevo arquivos existentes: ${existing.map((file) => file.path).join(', ')}`);

  const edits: PlannedEdit[] = [];
  const manual: string[] = [];
  const edit = (path: string, summary: string, apply: (text: string) => string | null, instruction: string) => {
    const file = join(root, path);
    if (!existsSync(file)) {
      manual.push(`${path} não existe nesta cópia do pacote: ${instruction}`);
      return;
    }
    const next = apply(readFileSync(file, 'utf8'));
    if (next === null) manual.push(`${path}: não achei o ponto de inserção; ${instruction}`);
    else edits.push({ path, content: next, summary });
  };
  const kindPlural = kind === 'template' ? 'templates' : 'elements';
  const entryImport = `import { ${names.entryVar} } from '../${names.folder.replace('src/', '')}/manifest.ts';`;
  const componentImport = `import { ${names.component} } from '../${names.folder.replace('src/', '')}/${names.component}.tsx';`;

  edit(
    'src/catalog/entries.ts',
    `importa ${names.entryVar} e o lista em ${kind === 'template' ? 'templateEntries' : 'elementEntries'}`,
    (text) => {
      const withImport = insertAboveMarker(text, 'imports', [entryImport]);
      return withImport === null ? null : insertAboveMarker(withImport, kindPlural, [`${names.entryVar},`]);
    },
    `importe ${names.entryVar} de ${names.folder}/manifest.ts e acrescente-o a ${kindPlural === 'templates' ? 'templateEntries' : 'elementEntries'}.`,
  );
  edit(
    'src/catalog/components.ts',
    `registra [${names.entryVar}, ${names.component}] em ${kindPlural}`,
    (text) => {
      const withImports = insertAboveMarker(text, 'imports', [entryImport, componentImport]);
      return withImports === null ? null : insertAboveMarker(withImports, kindPlural, [`[${names.entryVar}, ${names.component}],`]);
    },
    `importe ${names.entryVar} e ${names.component} e acrescente [${names.entryVar}, ${names.component}] ao registro de ${kindPlural}.`,
  );
  edit(
    'tests/golden/run.ts',
    `registra a suíte golden "${names.slug}" (sem hashes até gravar com --update)`,
    (text) => {
      const withSuite = insertAboveMarker(text, 'suites', [`'${names.slug}': { frames: [${GOLDEN_FRAMES.join(', ')}], hashes: '${names.slug}.hashes.json', doc: '${names.slug}-demo.json' },`]);
      return withSuite === null ? null : insertAboveMarker(withSuite, 'suite-docs', [`//   ${names.slug.padEnd(14)} examples/${names.slug}-demo.json`]);
    },
    `acrescente a suíte '${names.slug}' em SUITES.`,
  );
  if (kind === 'template') {
    edit('tests/manifest.test.ts', `acrescenta ${id}@1 à lista esperada de templates`, (text) => insertManifestTestId(text, `${id}@1`), `acrescente '${id}@1' à lista de ids de templates, na ordem do manifesto.`);
  }
  return { files, edits, manual, names };
}

export function applyPlan(plan: Plan, root: string): void {
  for (const file of plan.files) {
    const target = join(root, file.path);
    mkdirSync(dirname(target), { recursive: true });
    // `wx`: a file that appeared after planning is an error, never an overwrite.
    writeFileSync(target, file.content, { flag: 'wx' });
  }
  for (const edit of plan.edits) writeFileSync(join(root, edit.path), edit.content);
}

/** Frames of the golden suite stub: the hook frame, the entrance and the settled state of a 90-frame example. */
const GOLDEN_FRAMES = [0, 6, 12, 30, 60, 89];
const EXAMPLE_FRAMES = 90;

function exampleHeader(): string {
  return `  "contract": "clipforge.animation-document",\n  "version": 2,\n  "width": 1080,\n  "height": 1920,\n  "fps": 30,\n  "brand": "pixel",\n`;
}

function templateFiles(n: Names): PlannedFile[] {
  const manifest = `import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * \`${n.id}\` v1 — [scaffold] one sentence on the story this template serves and the reference it follows.
 *
 * A published version is immutable: a change of props, duration rule or of any pixel of an existing frame needs
 * \`version: 2\` next to this one (references/new-template.md, "Versões").
 */
export const ${n.entryVar} = defineEntry({
  id: '${n.id}',
  version: 1,
  name: '${n.title}',
  description: '[scaffold] descreva em uma frase o que a cena mostra e para qual história ela serve.',
  category: '${n.family}',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  // alpha: false because the template paints its own full-frame background; true only if it draws just its own shapes.
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    title: { type: 'text', required: true, maxChars: 60, maxLines: 3, label: 'Título' },
    subtitle: { type: 'text', required: false, maxChars: 80, maxLines: 2, label: 'Subtítulo' },
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
  },
});

/** Props as the component receives them: the validator already applied the defaults. */
export interface ${n.propsType} {
  title: string;
  subtitle?: string;
  background: string;
  textColor: string;
}
`;
  const logic = `/** Pure helpers of ${n.id} (no React): any frame is computed directly, in any seek order. */
import { pixel } from '../../../brand/pixel.ts';
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

const ENTER_CURVE = cubicBezier(...pixel.motion.enterCurve);

/** Font size by length, decided from the props alone (no text measurement before \`ready\`). */
export function titleFontSize(title: string): number {
  const length = [...title].length;
  if (length <= 18) return 120;
  if (length <= 36) return 100;
  return 84;
}

/** Vertical offset (px) of a block entering \`delay\` frames after the scene start; 0 once settled. */
export function enterOffset(frame: number, delay = 0): number {
  return interpolate(frame, [delay, delay + pixel.motion.enterFrames], [28, 0], { easing: ENTER_CURVE });
}

/** Width (px) of the accent bar under the title. */
export function barWidth(frame: number): number {
  return interpolate(frame, [4, 4 + pixel.motion.enterFrames + 6], [0, 168], { easing: ENTER_CURVE });
}
`;
  const component = `import type { CSSProperties } from 'react';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { CONSERVATIVE_MARGINS } from '../../../lint/math.ts';
import { barWidth, enterOffset, titleFontSize } from './logic.ts';
import { ${n.entryVar}, type ${n.propsType} } from './manifest.ts';

/**
 * Conservative safe area of the layout lint (docs/index.html#animacao-lint): the main text never sits under the
 * platform UI. Read from the lint itself, so a revised area (15/12/2026) reaches new templates without edits here.
 */
const SAFE = CONSERVATIVE_MARGINS;

/**
 * ${n.id} v1 — [scaffold] starting point: the title is readable on frame 0 (hook rule), nothing animates by
 * opacity (translucent text next to other effects breaks the double-render determinism, references/new-template.md)
 * and every text carries a \`textMark\` so the layout lint can point at the prop to change.
 */
export function ${n.component}({ props }: { props: ${n.propsType} }) {
  const frame = useFrame();
  const background = useColor(props.background);
  const textColor = useColor(props.textColor);
  const accent = useColor('accent');
  const display = useFontFamily('display');
  const body = useFontFamily('body');

  const box: CSSProperties = {
    position: 'absolute',
    top: SAFE.top,
    bottom: SAFE.bottom,
    left: SAFE.left,
    right: SAFE.right,
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 36,
    textAlign: 'center',
  };
  const title: CSSProperties = {
    margin: 0,
    color: textColor,
    fontFamily: display,
    fontWeight: 800,
    fontSize: titleFontSize(props.title),
    lineHeight: 1.04,
    letterSpacing: '-0.01em',
    whiteSpace: 'pre-wrap',
    overflowWrap: 'anywhere',
    transform: \`translateY(\${enterOffset(frame).toFixed(3)}px)\`,
  };
  const subtitle: CSSProperties = {
    margin: 0,
    color: textColor,
    fontFamily: body,
    fontWeight: 500,
    fontSize: 48,
    lineHeight: 1.2,
    transform: \`translateY(\${enterOffset(frame, 6).toFixed(3)}px)\`,
  };
  return (
    <div style={{ position: 'absolute', inset: 0, background }}>
      <div style={box}>
        <h1 {...textMark({ prop: '/title', maxLines: ${n.entryVar}.props.title.maxLines })} style={title}>{props.title}</h1>
        <div style={{ width: Number(barWidth(frame).toFixed(3)), height: 10, borderRadius: 5, background: accent }} />
        {props.subtitle !== undefined && (
          <p {...textMark({ prop: '/subtitle', role: 'secondary', maxLines: ${n.entryVar}.props.subtitle.maxLines })} style={subtitle}>{props.subtitle}</p>
        )}
      </div>
    </div>
  );
}
`;
  const scene = {
    id: randomUUID(),
    name: `${n.title} (exemplo)`,
    kind: 'template',
    template: { id: n.id, version: 1 },
    timing: { durationFrames: EXAMPLE_FRAMES },
    props: { title: 'Título de exemplo', subtitle: 'Troque pelo conteúdo real da história, com a fonte.' },
  };
  const example = `{\n${exampleHeader()}  "scenes": [\n${indent(JSON.stringify(scene, null, 2), 4)}\n  ]\n}\n`;
  return [
    { path: `${n.folder}/manifest.ts`, content: manifest },
    { path: `${n.folder}/logic.ts`, content: logic },
    { path: `${n.folder}/${n.component}.tsx`, content: component },
    { path: `tests/${n.slug}.test.ts`, content: testFile('template', n) },
    { path: `examples/${n.slug}-demo.json`, content: example },
  ];
}

function elementFiles(n: Names): PlannedFile[] {
  const manifest = `import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * \`${n.id}\` v1 — [scaffold] one sentence on what this layer draws and where a template or a document uses it.
 *
 * A published version is immutable: a change of props, duration rule or of any pixel of an existing frame needs
 * \`version: 2\` next to this one (references/new-template.md, "Versões").
 */
export const ${n.entryVar} = defineEntry({
  id: '${n.id}',
  version: 1,
  name: '${n.title}',
  description: '[scaffold] descreva em uma frase o que a camada desenha.',
  category: '${n.family}',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: true because it draws only its own box, never a full-frame background, so it can go over video in the
  // overlay mode (references/overlay.md). Set false if it paints the whole frame.
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 24, maxLines: 1, label: 'Texto' },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920, label: 'Centro vertical (px)' },
    background: { type: 'color', required: false, default: 'fg', label: 'Fundo' },
    textColor: { type: 'color', required: false, default: 'bg', label: 'Cor do texto' },
  },
});

/** Props as the component receives them: the validator already applied the defaults. */
export interface ${n.propsType} {
  text: string;
  y: number;
  background: string;
  textColor: string;
}
`;
  const logic = `/** Pure helpers of ${n.id} (no React): any frame is computed directly, in any seek order. */
import { pixel } from '../../../brand/pixel.ts';
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

const ENTER_CURVE = cubicBezier(...pixel.motion.enterCurve);

/** Vertical offset (px) of the entrance; 0 once settled. */
export function enterOffset(frame: number): number {
  return interpolate(frame, [0, pixel.motion.enterFrames], [28, 0], { easing: ENTER_CURVE });
}

/** Scale of the entrance, from 0.94 to 1. */
export function enterScale(frame: number): number {
  return interpolate(frame, [0, pixel.motion.enterFrames], [0.94, 1], { easing: ENTER_CURVE });
}
`;
  const component = `import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { enterOffset, enterScale } from './logic.ts';
import { ${n.entryVar}, type ${n.propsType} } from './manifest.ts';

/**
 * ${n.id} v1 — [scaffold] starting point: a pill with one line of text. The frame is relative to the layer start, so
 * the entrance plays when the layer begins. Nothing animates by opacity (translucent text can break the double-render
 * determinism, references/new-template.md) and the text carries a \`textMark\` for the layout lint.
 */
export function ${n.component}({ props }: { props: ${n.propsType} }) {
  const frame = useFrame();
  const background = useColor(props.background);
  const textColor = useColor(props.textColor);
  const family = useFontFamily('display');
  return (
    <div style={{ position: 'absolute', left: 0, right: 0, top: props.y, display: 'flex', justifyContent: 'center', transform: 'translateY(-50%)' }}>
      <div
        {...textMark({ prop: '/text', place: '/y', maxLines: ${n.entryVar}.props.text.maxLines })}
        style={{
          background,
          color: textColor,
          fontFamily: family,
          fontWeight: 800,
          fontSize: 52,
          lineHeight: 1.1,
          whiteSpace: 'nowrap',
          padding: '20px 44px',
          borderRadius: 999,
          transform: \`translateY(\${enterOffset(frame).toFixed(3)}px) scale(\${enterScale(frame).toFixed(5)})\`,
        }}
      >
        {props.text}
      </div>
    </div>
  );
}
`;
  const ids = [randomUUID(), randomUUID(), randomUUID()];
  const scene = {
    id: ids[0],
    name: `${n.title} (exemplo)`,
    kind: 'layers',
    timing: { durationFrames: EXAMPLE_FRAMES },
    layers: [
      { id: ids[1], element: { id: 'basic.solid', version: 1 }, startFrame: 0, endFrame: EXAMPLE_FRAMES, z: 0, props: { color: 'bg' } },
      { id: ids[2], element: { id: n.id, version: 1 }, startFrame: 0, endFrame: EXAMPLE_FRAMES, z: 1, props: { text: 'Texto de exemplo' } },
    ],
  };
  const example = `{\n${exampleHeader()}  "scenes": [\n${indent(JSON.stringify(scene, null, 2), 4)}\n  ]\n}\n`;
  return [
    { path: `${n.folder}/manifest.ts`, content: manifest },
    { path: `${n.folder}/logic.ts`, content: logic },
    { path: `${n.folder}/${n.component}.tsx`, content: component },
    { path: `tests/${n.slug}.test.ts`, content: testFile('element', n) },
    { path: `examples/${n.slug}-demo.json`, content: example },
  ];
}

function indent(text: string, spaces: number): string {
  const pad = ' '.repeat(spaces);
  return text.split('\n').map((line) => pad + line).join('\n');
}

function testFile(kind: Kind, n: Names): string {
  const textProp = kind === 'template' ? '/title' : '/text';
  const listName = kind === 'template' ? 'templateEntries' : 'elementEntries';
  const logicChecks =
    kind === 'template'
      ? `  test('the title font shrinks with the length and the entrance settles', () => {
    assert.ok(titleFontSize('curto') > titleFontSize('x'.repeat(30)));
    assert.ok(titleFontSize('x'.repeat(30)) > titleFontSize('x'.repeat(50)));
    assert.ok(enterOffset(0) > 0);
    assert.ok(Math.abs(enterOffset(60)) < 1e-9);
    assert.ok(Math.abs(barWidth(0)) < 1e-9);
    assert.ok(Math.abs(barWidth(60) - 168) < 1e-9);
  });`
      : `  test('the entrance settles and holds', () => {
    assert.ok(enterOffset(0) > 0);
    assert.ok(Math.abs(enterOffset(60)) < 1e-9);
    assert.ok(enterScale(0) < 1);
    assert.ok(Math.abs(enterScale(60) - 1) < 1e-9);
  });`;
  const logicImport = kind === 'template' ? 'barWidth, enterOffset, titleFontSize' : 'enterOffset, enterScale';
  return `// ${n.id}: catalog registration, pure logic, example validation and the purity of the static render.
// Pixels belong to the golden suite \`${n.slug}\` (npm run test:golden -- --suite ${n.slug}), recorded on the GPU machine.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { ${listName} } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { ${n.entryVar} } from '../src/${kind === 'template' ? 'templates' : 'elements'}/${n.family}/${n.name}/manifest.ts';
import { ${logicImport} } from '../src/${kind === 'template' ? 'templates' : 'elements'}/${n.family}/${n.name}/logic.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

describe('${n.id}', () => {
  test('is in the catalog once, vertical 1080 x 1920', () => {
    assert.equal(${listName}.filter((entry) => entry.id === '${n.id}' && entry.version === 1).length, 1);
    assert.deepEqual(${n.entryVar}.constraints.sizes, [{ width: 1080, height: 1920 }]);
    assert.ok(manifest.${kind === 'template' ? 'templates' : 'elements'}.some((entry) => entry.id === '${n.id}'));
  });

${logicChecks}

  test('the example validates against the real manifest', () => {
    const result = validateExample(manifest, '${n.slug}-demo.json');
    assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), []);
    assert.ok(result.composition);
  });

  test('draws the text on frame 0 with the lint mark, and any seek order gives the same markup', () => {
    const composition = validateExample(manifest, '${n.slug}-demo.json').composition!;
    const first = render.renderFrame(composition, 0);
    assert.ok(first.includes('data-cf-text="${textProp}"'), 'o texto precisa de textMark');
    const frames = [0, 6, 30, 89];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    const backward = [...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse();
    assert.deepEqual(forward, backward);
  });
});
`;
}

export function describePlan(plan: Plan): string[] {
  return [...plan.files.map((file) => `cria   ${file.path}`), ...plan.edits.map((edit) => `edita  ${edit.path}: ${edit.summary}`), ...plan.manual.map((line) => `MANUAL ${line}`)];
}

function nextSteps(kind: Kind, n: Names): string[] {
  return [
    '',
    'Próximos passos (guia completo: skills/clipforge-animation-engine/references/new-template.md):',
    `  1. Troque os trechos "[scaffold]" (descrição, comentários) e o texto do exemplo pelo conteúdo real; o teste "no scaffold placeholder survives" falha até não sobrar nenhum`,
    '  2. npm run build && npm test && npm run lint:determinism',
    `  3. npm run lint:example -- examples/${n.slug}-demo.json   (lint de layout no renderer real; 0 erros)`,
    `  4. npm run test:golden -- --suite ${n.slug} --update       (grava os hashes na máquina com GPU/software de referência; determinismo nos dois sentidos)`,
    `  5. Escreva references/${kind === 'template' ? 'template' : 'elements'}-${n.slug}.md, ligue-o no SKILL.md e registre no CHANGELOG.md.`,
  ];
}

function parseArgs(argv: string[]): { kind: Kind; id: string; root: string; dryRun: boolean } {
  const positional: string[] = [];
  let root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
  let dryRun = false;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--dry-run') dryRun = true;
    else if (argv[i] === '--root') {
      const value = argv[++i];
      if (!value) throw new ScaffoldError('--root precisa de uma pasta.');
      root = resolve(value);
    } else if (argv[i].startsWith('--')) throw new ScaffoldError(`opção desconhecida: ${argv[i]}`);
    else positional.push(argv[i]);
  }
  const [kind, id] = positional;
  if ((kind !== 'template' && kind !== 'element') || !id || positional.length !== 2) {
    throw new ScaffoldError('uso: npm run new -- <template|element> <grupo>.<nome> [--dry-run]');
  }
  return { kind, id, root, dryRun };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const { kind, id, root, dryRun } = parseArgs(process.argv.slice(2));
    const plan = planScaffold(kind, id, root);
    if (dryRun) {
      console.log([`(simulação em ${root}; nada foi gravado)`, ...describePlan(plan)].join('\n'));
    } else {
      applyPlan(plan, root);
      console.log([`${kind} ${id} criado em ${relative(process.cwd(), root) || '.'}`, ...describePlan(plan), ...nextSteps(kind, plan.names)].join('\n'));
    }
  } catch (error) {
    if (!(error instanceof ScaffoldError)) throw error;
    console.error(error.message);
    process.exitCode = 1;
  }
}
