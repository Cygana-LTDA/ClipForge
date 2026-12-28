import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { buildManifest, serializeManifest } from '../src/manifest/build.ts';
import { validateManifest, validateManifestText } from '../src/manifest/validate-manifest.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { validateDocument } from '../src/validate/document.ts';
import { fixturesRoot, packageRoot, repoRoot } from './helpers/fixtures.ts';

const pkg = JSON.parse(readFileSync(join(packageRoot, 'package.json'), 'utf8'));

describe('manifest generation', () => {
  test('is byte-for-byte deterministic', () => {
    const first = generateManifestText();
    const second = generateManifestText();
    assert.equal(first, second);
    assert.ok(first.endsWith('}\n'));
    assert.ok(!first.includes('\r'));
  });

  test('does not depend on declaration order', () => {
    const input = { packageName: 'p', packageVersion: '1.0.0', runtimeContractVersion: 1, brands };
    const a = serializeManifest(buildManifest({ ...input, templates: templateEntries, elements: elementEntries }));
    const b = serializeManifest(buildManifest({ ...input, templates: [...templateEntries].reverse(), elements: [...elementEntries].reverse() }));
    assert.equal(a, b);
  });

  test('passes the manifest validator and carries package and runtime versions', () => {
    const text = generateManifestText();
    const result = validateManifestText(text);
    assert.deepEqual(result.issues, []);
    const manifest = JSON.parse(text) as AnimationManifest;
    assert.deepEqual(manifest.package, { name: pkg.name, version: pkg.version });
    assert.equal(manifest.runtime.contractVersion, 1);
    assert.deepEqual(
      manifest.templates.map((t) => `${t.id}@${t.version}`),
      [
        'basic.title-card@1',
        'curiosity.scene@1',
        'curiosity.scene@2',
        'curiosity.scene@3',
        'curiosity.scene@4',
        'data-sound.metric@1',
        'data-sound.metric@2',
        'data-sound.metric@3',
        'data-sound.metric@4',
        'data-sound.sequence@1',
        'data-sound.sequence@2',
        'data-sound.sequence@3',
        'data-sound.sequence@4',
        'dev-board.scene@1',
        'dev-board.scene@2',
        'dev-board.scene@3',
        'dev-board.scene@4',
        'flow.handoff@1',
        'flow.handoff@2',
        'flow.handoff@3',
        'flow.handoff@4',
        'keyword-pill.scene@1',
        'keyword-pill.scene@2',
        'keyword-pill.scene@3',
        'keyword-pill.scene@4',
        'maps.compare@1',
        'maps.timeline@1',
        'story.countdown@1',
        'story.countdown@2',
        'story.countdown@3',
        'story.hook-reveal@1',
        'story.hook-reveal@2',
        'story.hook-reveal@3',
        'story.hook-reveal@4',
        'story.myth-truth@1',
        'story.myth-truth@2',
        'story.myth-truth@3',
        'story.myth-truth@4',
        'story.rapid-facts@1',
        'story.rapid-facts@2',
        'story.rapid-facts@3',
        'tech-stage.scene@1',
        'tech-stage.scene@2',
        'tech-stage.scene@3',
        'tech-stage.scene@4',
      ],
    );
  });

  test('the entries the user retired stay out, and nothing takes their ids', () => {
    // docs/index.html#animacao-catalogo; the shared fixtures documents/invalid/retired-* show what an old document gets.
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    assert.deepEqual([...manifest.templates, ...manifest.elements].filter((entry) => ['cast.counter', 'character.person', 'character.team', 'character.eye'].includes(entry.id)), []);
  });

  test('every kit has the token of a highlighted word (text.caption v5, story.hook-reveal v2, curiosity.scene v2)', () => {
    for (const brand of brands) assert.ok(brand.colors.accentHi, brand.id);
  });

  test('brand fonts point to real files with the declared SHA-256', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    for (const brand of manifest.brands) {
      for (const font of brand.fonts) {
        const actual = createHash('sha256').update(readFileSync(join(repoRoot, font.file))).digest('hex');
        assert.equal(font.sha256, actual, `${brand.id}/${font.token}`);
        assert.ok(!('license' in font), 'only contract fields are published');
      }
    }
  });

  test('entries shared with the fixture manifest are identical to it', () => {
    // The C# validator is tested against fixtures/manifest; the real manifest
    // must describe basic.* exactly the same way. The fixture is a v1, which only knows the vertical: the
    // horizontal of an entry is not there, and the shared fixtures of formats.manifest.json cover it.
    const fixture = JSON.parse(readFileSync(join(fixturesRoot, 'manifest', 'animation.manifest.json'), 'utf8')) as AnimationManifest;
    const real = JSON.parse(generateManifestText()) as AnimationManifest;
    for (const list of ['templates', 'elements'] as const) {
      for (const entry of real[list]) {
        const twin = fixture[list].find((e) => e.id === entry.id && e.version === entry.version);
        if (!twin) continue;
        const { owner: _owner, formats: _formats, ...rules } = entry; // owner: whose it is, which no rule of the validators reads
        const sizes = rules.constraints.sizes.filter(({ width }) => width === 1080);
        assert.deepEqual({ ...rules, constraints: { ...rules.constraints, sizes } }, twin, `${list} ${entry.id}`);
      }
    }
  });

  test('the generated manifest validates the title-card fixture documents', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const pixelFonts = manifest.brands.find((b) => b.id === 'pixel')!.fonts.map((f) => ({ file: f.file, sha256: f.sha256 }));
    const text = readFileSync(join(fixturesRoot, 'documents', 'valid', 'title-card-minimal.json'), 'utf8');
    const result = validateDocument(text, { manifest, transcripts: [], narrations: [], assets: [], fonts: pixelFonts });
    assert.deepEqual(result.issues, []);
    assert.equal(result.composition?.scenes[0].kind, 'template');
  });
});

describe('manifest validator extras', () => {
  const base = () => JSON.parse(generateManifestText()) as AnimationManifest;

  test('rejects a default on an asset prop (no document-independent value)', () => {
    const manifest = base();
    (manifest.templates[0].props as Record<string, unknown>).picture = {
      type: 'asset',
      required: false,
      kinds: ['image'],
      default: 'e1000000-0000-4000-8000-000000000001',
    };
    const result = validateManifest(manifest);
    assert.deepEqual(
      result.issues.map((i) => [i.code, i.path]),
      [['manifest.default_invalid', '/templates/0/props/picture/default']],
    );
  });

  // The same table as in MotionCurveTests.cs (Track_props_of_a_manifest).
  test('track props: a range is required and the default is a fixed value inside it', () => {
    const text = readFileSync(join(fixturesRoot, 'manifest', 'templates.manifest.json'), 'utf8');
    const cases: [Record<string, unknown>, string[]][] = [
      [{ min: 0, max: 1 }, []],
      [{ min: 0, max: 1, default: { value: 1 } }, []],
      [{ max: 1 }, ['manifest.prop_schema_invalid /min']],
      [{ min: 2, max: 1 }, ['manifest.prop_schema_invalid /max']],
      [{ min: 0, max: 1, unit: 'px' }, ['manifest.prop_schema_invalid /unit']],
      [{ min: 0, max: 1, default: 1 }, ['manifest.default_invalid /default']],
      [{ min: 0, max: 1, default: { value: 2 } }, ['manifest.default_invalid /default']],
      [{ min: 0, max: 1, default: { points: [{ frame: 0, value: 1 }] } }, ['manifest.default_invalid /default']],
      [{ min: 0, max: 1, along: 'road' }, []],
      [{ min: 0, max: 1, along: 'sea' }, ['manifest.prop_schema_invalid /along']],
      [{ min: 0, max: 1, along: 1 }, ['manifest.prop_schema_invalid /along']],
    ];
    for (const [fields, expected] of cases) {
      const manifest = JSON.parse(text) as AnimationManifest;
      const last = manifest.templates.length - 1;
      Object.assign(manifest.templates[last].props, { x: { type: 'track', required: false, ...fields }, road: { type: 'path', required: true } });
      const at = `/templates/${last}/props/x`;
      assert.deepEqual(validateManifest(manifest).issues.map(({ code, path }) => `${code} ${path.replace(at, '')}`), expected, JSON.stringify(fields));
    }
  });

  test('rejects required/default inside list.of', () => {
    const manifest = base();
    (manifest.templates[0].props as Record<string, unknown>).tags = {
      type: 'list',
      required: false,
      min: 0,
      max: 3,
      of: { type: 'text', required: true, maxChars: 10, maxLines: 1 },
    };
    const result = validateManifest(manifest);
    assert.deepEqual(
      result.issues.map((i) => [i.code, i.path]),
      [['manifest.prop_schema_invalid', '/templates/0/props/tags/of/required']],
    );
  });

  test('rejects a font file path that escapes the repository', () => {
    const manifest = base();
    manifest.brands[0].fonts[0].file = '../outside/font.ttf';
    const result = validateManifest(manifest);
    assert.deepEqual(
      result.issues.map((i) => [i.code, i.path]),
      [['schema.format', '/brands/0/fonts/0/file']],
    );
  });
});
