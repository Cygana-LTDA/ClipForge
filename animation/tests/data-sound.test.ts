// F2 catalog: manifest entries of the data elements and DataSound templates,
// the demo document against the generated manifest, and frames rendered to
// static HTML (structure, hard cuts, purity, minimum text size).
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { lintTree } from '../scripts/lib/determinism.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition, ResolvedTemplateScene } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { validateDocument, type ValidationContext } from '../src/validate/document.ts';
import { importTsx } from './helpers/bundle.ts';
import { packageRoot } from './helpers/fixtures.ts';

interface DataRenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
  renderOutsideComposition(id: string): string;
}

const DEMO = join(packageRoot, 'examples', 'data-sound-demo.json');
let mod: DataRenderModule;
let manifest: AnimationManifest;
let context: ValidationContext;

before(async () => {
  mod = await importTsx<DataRenderModule>('tests/helpers/data-render-entry.tsx');
  manifest = JSON.parse(generateManifestText()) as AnimationManifest;
  const pixel = manifest.brands.find((b) => b.id === 'pixel')!;
  context = { manifest, transcripts: [], narrations: [], assets: [], fonts: pixel.fonts.map((f) => ({ file: f.file, sha256: f.sha256 })) };
});

function validate(doc: unknown) {
  return validateDocument(JSON.stringify(doc), context);
}

function demo(): any {
  return JSON.parse(readFileSync(DEMO, 'utf8'));
}

function resolveDemo(): ResolvedComposition {
  const result = validateDocument(readFileSync(DEMO, 'utf8'), context);
  assert.deepEqual(result.issues, []);
  return result.composition!;
}

/** The demo rewritten as one `data-sound.metric` scene per metric (same frames per metric). */
function demoAsScenes(): any {
  const doc = demo();
  const sequence = doc.scenes[0];
  const { metrics, ...shared } = sequence.props;
  doc.scenes = metrics.map((metric: any, i: number) => ({
    id: `d5000000-0000-4000-8000-0000000001${String(i).padStart(2, '0')}`,
    name: `Métrica ${i + 1}`,
    kind: 'template',
    template: { id: 'data-sound.metric', version: doc.scenes[0].template.version },
    timing: { durationFrames: 120 },
    props: { ...metric, ...shared, page: i + 1, pageCount: metrics.length },
    transition: { kind: 'cut' },
  }));
  return doc;
}

const texts = (html: string) => [...html.matchAll(/>([^<>]+)</g)].map((m) => m[1]);
const visual = (html: string) => html.replace(/data-cf-(?:local-)?frame="\d+"/g, '');

describe('F2 manifest entries', () => {
  test('templates and elements are published with their ids', () => {
    const ids = (list: { id: string; version: number }[]) => list.map((e) => `${e.id}@${e.version}`);
    for (const id of ['data-sound.metric@1', 'data-sound.sequence@1', 'data-sound.metric@2', 'data-sound.sequence@2']) assert.ok(ids(manifest.templates).includes(id), id);
    for (const id of [
      'data.line-chart@1',
      'data.number-ticker@1',
      'data.pagination-dots@1',
      'data.ghost-icon@1',
      'text.pill@1',
      'text.number-badge@1',
      'label.source-footnote@1',
      'texture.grain@1',
    ]) {
      assert.ok(ids(manifest.elements).includes(id), id);
    }
    assert.equal(manifest.templates.length, templateEntries.length);
    assert.equal(manifest.elements.length, elementEntries.length);
  });

  test('duration rules: one metric is 2–6 s; the sequence is perItem over metrics', () => {
    const metric = manifest.templates.find((t) => t.id === 'data-sound.metric')!;
    assert.deepEqual(metric.durationRule, { kind: 'range', minFrames: 60, maxFrames: 180 });
    const sequence = manifest.templates.find((t) => t.id === 'data-sound.sequence')!;
    assert.deepEqual(sequence.durationRule, { kind: 'perItem', itemsProp: 'metrics', minFramesPerItem: 60, maxFramesPerItem: 180 });
    assert.equal(sequence.props.metrics.type, 'list');
  });

  test('every text-size prop respects the 24 px minimum', () => {
    for (const entry of [...manifest.elements, ...manifest.templates]) {
      const size = entry.props.size;
      if (size && size.type === 'integer' && ['data.number-ticker', 'label.source-footnote'].includes(entry.id)) assert.ok(size.min >= 24, entry.id);
    }
  });

  test('the brand publishes the saturated data palette', () => {
    const colors = manifest.brands.find((b) => b.id === 'pixel')!.colors;
    for (const token of ['data.cyan', 'data.pink', 'data.purple', 'data.orange', 'data.green', 'data.red']) {
      assert.match(colors[token], /^#[0-9A-F]{6}$/, token);
    }
  });
});

describe('DataSound demo document', () => {
  test('validates against the generated manifest with no issue (6 metrics, 24 s)', () => {
    const composition = resolveDemo();
    assert.equal(composition.durationFrames, 720);
    const scene = composition.scenes[0] as ResolvedTemplateScene;
    assert.equal(scene.template.id, 'data-sound.sequence');
    assert.equal((scene.props.metrics as unknown[]).length, 6);
    assert.equal(composition.data.length, 6);
  });

  test('its data is clearly marked as placeholder', () => {
    for (const series of demo().data) {
      assert.match(series.label, /PLACEHOLDER/);
      assert.match(series.source.title, /PLACEHOLDER/);
      assert.match(series.source.publisher, /PLACEHOLDER/);
    }
  });

  test('the perItem rule rejects too short or too long sequences', () => {
    const short = demo();
    short.scenes[0].timing.durationFrames = 6 * 60 - 1;
    assert.ok(validate(short).issues.some((i) => i.code === 'duration_rule.violation'));
    const long = demo();
    long.scenes[0].timing.durationFrames = 6 * 180 + 1;
    assert.ok(validate(long).issues.some((i) => i.code === 'duration_rule.violation'));
  });

  test('a metric with an unknown series or icon is rejected (never repaired)', () => {
    const doc = demo();
    doc.scenes[0].props.metrics[0].dataRef = 'nope';
    doc.scenes[0].props.metrics[1].icon = 'unicorn';
    const codes = validate(doc).issues.map((i) => `${i.code} ${i.path}`);
    assert.ok(codes.includes('props.data_ref.not_found /scenes/0/props/metrics/0/dataRef'), codes.join('\n'));
    assert.ok(codes.includes('props.enum.invalid /scenes/0/props/metrics/1/icon'), codes.join('\n'));
  });

  test('the per-scene form (data-sound.metric) also validates', () => {
    const result = validate(demoAsScenes());
    assert.deepEqual(result.issues, []);
    assert.equal(result.composition!.scenes.length, 6);
  });
});

describe('DataSound frames (static render)', () => {
  test('no intro: pill, title, year, value and source are on screen at frame 0', () => {
    const html = mod.renderFrame(resolveDemo(), 0);
    const t = texts(html);
    assert.ok(t.includes('If History Had Sound'));
    assert.ok(t.includes('WORLD POPULATION (PLACEHOLDER)'));
    assert.ok(t.includes('1800'));
    assert.ok(t.includes('980M'));
    assert.ok(t.some((s) => s.startsWith('Source: PLACEHOLDER')));
    assert.doesNotMatch(html, /opacity:\s*0[;"]/);
  });

  test('v3 on dark is v2, and on another surface the whole metric is in its ink', () => {
    const at = (version: number, surface?: string) => {
      const doc = demo();
      doc.scenes[0].template.version = version;
      if (surface) doc.scenes[0].props.surface = surface;
      const result = validate(doc);
      assert.deepEqual(result.issues, []);
      return mod.renderFrame(result.composition!, 60);
    };
    assert.equal(at(3), at(2));
    const light = at(3, 'light');
    // The black, the white and the grays of v2; the grain and the shadow are not inks.
    assert.doesNotMatch(light, /(color|background|stroke|fill)(:|=")#(000000|FFFFFF|8A8A8A|4A4A4A|3A3A3A|C8C8C8)/i);
  });

  test('counters follow the head and end on the last point', () => {
    const composition = resolveDemo();
    assert.ok(texts(mod.renderFrame(composition, 115)).includes('2025'));
    assert.ok(texts(mod.renderFrame(composition, 115)).includes('8.2B'));
    // Step curve (speed record, metric 4): the value holds between records.
    const speed = texts(mod.renderFrame(composition, 360));
    assert.ok(speed.includes('1906') && speed.includes('41 km/h'), speed.join('|'));
  });

  test('hard cut: the next metric starts from scratch on its first frame', () => {
    const composition = resolveDemo();
    const last = mod.renderFrame(composition, 119);
    const first = mod.renderFrame(composition, 120);
    assert.ok(texts(last).includes('WORLD POPULATION (PLACEHOLDER)'));
    assert.ok(!texts(first).includes('WORLD POPULATION (PLACEHOLDER)'));
    assert.ok(texts(first).includes('LIFE EXPECTANCY (PLACEHOLDER)'));
    assert.ok(texts(first).includes('29.0 YEARS'));
    assert.match(last, /stroke="#00E5FF"/);
    assert.match(first, /stroke="#FF2E93"/);
    assert.doesNotMatch(first, /#00E5FF/, 'nothing of the previous metric color survives');
  });

  test('the sequence and one scene per metric draw the same frames', () => {
    const sequence = resolveDemo();
    const scenes = validate(demoAsScenes()).composition!;
    // Strip the scene/frame bookkeeping and the lint marks (their prop pointers differ: /metrics/k/title vs /title);
    // only the drawing must match.
    const drawing = (html: string) => visual(html).replace(/data-cf-(?:scene|text|place|role|max-lines)="[^"]*"/g, '');
    for (const frame of [0, 45, 119, 120, 250, 361, 599, 719]) {
      assert.equal(drawing(mod.renderFrame(sequence, frame)), drawing(mod.renderFrame(scenes, frame)), `frame ${frame}`);
    }
  });

  test('lint marks point every text at the prop that holds or places it', () => {
    const html = mod.renderFrame(resolveDemo(), 130); // metric 1 of the sequence
    const marks = [...html.matchAll(/data-cf-text="([^"]*)"((?: data-cf-[a-z-]+="[^"]*")*)/g)].map((m) => m[1] + m[2]);
    assert.ok(marks.includes('/metrics/1/title data-cf-place="/layout" data-cf-max-lines="2"'), marks.join('\n'));
    assert.ok(marks.includes('/pillText data-cf-max-lines="1"'), marks.join('\n'));
    assert.ok(marks.includes('/metrics/1/dataRef data-cf-place="/layout"'), marks.join('\n'));
    assert.ok(marks.includes('/metrics/1/dataRef data-cf-place="/layout" data-cf-role="secondary"'), marks.join('\n'));
    assert.ok(marks.includes('/xFormat data-cf-place="/layout" data-cf-role="secondary"'), marks.join('\n'));
    assert.ok(marks.includes('/xFormat data-cf-place="/layout"'), marks.join('\n'));
  });

  test('a frame is a pure function of (composition, frame)', () => {
    const composition = resolveDemo();
    const frames = [0, 33, 119, 120, 400, 719];
    const forward = frames.map((f) => mod.renderFrame(composition, f));
    const backward = [...frames].reverse().map((f) => mod.renderFrame(composition, f)).reverse();
    assert.deepEqual(forward, backward);
    assert.notEqual(visual(forward[0]), visual(forward[1]), 'the line moves');
  });

  test('pagination marks the active metric', () => {
    const composition = resolveDemo();
    const dots = (html: string) => [...html.matchAll(/border-radius:7px;background:(#[0-9A-F]{6})/g)].map((m) => m[1]);
    assert.deepEqual(dots(mod.renderFrame(composition, 130)), ['#4A4A4A', '#FF2E93', '#4A4A4A', '#4A4A4A', '#4A4A4A', '#4A4A4A']);
  });

  test('every rendered text is at least 24 px', () => {
    const composition = resolveDemo();
    for (const frame of [0, 60, 119, 120, 360, 719]) {
      for (const m of mod.renderFrame(composition, frame).matchAll(/font-size:(\d+(?:\.\d+)?)px/g)) {
        assert.ok(Number(m[1]) >= 24, `frame ${frame}: ${m[0]}`);
      }
    }
  });

  test('fill and step variants draw an area and a staircase', () => {
    const composition = resolveDemo();
    assert.match(mod.renderFrame(composition, 300), /<path d="M[^"]+Z" fill="url\(#/, 'cars: filled area');
    assert.doesNotMatch(mod.renderFrame(composition, 60), /Z" fill="url\(#/, 'population: no area');
  });

  test('v2 defaults to the safe layout; v1 keeps reference as default and its frames (15/12/2026)', () => {
    for (const id of ['data-sound.metric', 'data-sound.sequence']) {
      const layout = (version: number) => manifest.templates.find((t) => t.id === id && t.version === version)!.props.layout;
      assert.equal(layout(1).default, 'reference', `${id}@1`);
      assert.equal(layout(2).default, 'safe', `${id}@2`);
      assert.deepEqual(layout(2).values, ['reference', 'safe'], `${id}@2`);
      // Everything else is the same template.
      const others = (version: number) => {
        const entry = manifest.templates.find((t) => t.id === id && t.version === version)!;
        const { layout: _layout, ...props } = entry.props;
        return { props, durationRule: entry.durationRule, constraints: entry.constraints };
      };
      assert.deepEqual(others(2), others(1), id);
    }
    assert.equal(demo().scenes[0].template.version, 2, 'the example uses v2');
    const at = (version: number, layout?: string) => {
      const doc = demo();
      doc.scenes[0].template.version = version;
      if (layout) doc.scenes[0].props.layout = layout;
      else delete doc.scenes[0].props.layout;
      return validate(doc).composition!;
    };
    // v2 only re-keys the ghost icon per frame (a raster-cache fix, invisible in the markup).
    const drawing = (html: string) => visual(html).replace(/data-cf-scene="[^"]*"/g, '');
    for (const frame of [0, 60, 300, 719]) {
      // v1 without layout draws the reference zones (value at y 1692), v2 without layout the safe ones.
      assert.equal(drawing(mod.renderFrame(at(1), frame)), drawing(mod.renderFrame(at(1, 'reference'), frame)), `v1 frame ${frame}`);
      assert.equal(drawing(mod.renderFrame(at(2), frame)), drawing(mod.renderFrame(at(1, 'safe'), frame)), `v2 frame ${frame}`);
      assert.equal(drawing(mod.renderFrame(at(2, 'reference'), frame)), drawing(mod.renderFrame(at(1), frame)), `v2 reference frame ${frame}`);
    }
    assert.match(mod.renderFrame(at(1), 60), /top:1692px/);
    assert.match(mod.renderFrame(at(2), 60), /top:1410px[^"]*">1.9B</);
  });

  test('layout "safe" moves the value and the source above y 1580', () => {
    const doc = demo();
    doc.scenes[0].props.layout = 'safe';
    const html = mod.renderFrame(validate(doc).composition!, 60);
    assert.match(html, /top:1410px[^"]*">1.9B</);
    assert.match(html, /top:1494px/);
  });

  test('<Composition> itself provides data[]: the bare runtime path draws DataSound', () => {
    // renderFrame uses <Composition> with no wrapper, exactly as the renderer
    // bundle (runtime/browser.tsx) and the Studio Player mount it.
    assert.ok(texts(mod.renderFrame(resolveDemo(), 0)).includes('980M'));
  });

  test('a dataRef hook outside a <Composition> fails with an explicit runtime code', () => {
    assert.throws(() => mod.renderOutsideComposition('population'), /runtime\.render_failed: dados da composição indisponíveis/);
  });

  test('an unknown series id fails explicitly (composition not validated)', () => {
    const composition = resolveDemo();
    const broken = { ...composition, data: composition.data.filter((s) => s.id !== 'population') };
    assert.throws(() => mod.renderFrame(broken, 0), /runtime\.render_failed: série "population" ausente de data\[\]/);
  });
});

describe('F2 elements as layers', () => {
  const layer = (n: number, id: string, props: Record<string, unknown>, z = n) => ({
    id: `e2000000-0000-4000-8000-0000000000${String(n).padStart(2, '0')}`,
    element: { id, version: 1 },
    startFrame: 0,
    endFrame: 90,
    z,
    props,
  });
  const layersDoc = () => {
    const doc = demo();
    doc.scenes = [
      {
        id: 'd6000000-0000-4000-8000-000000000001',
        name: 'Camadas F2',
        kind: 'layers',
        timing: { durationFrames: 90 },
        layers: [
          layer(1, 'basic.solid', { color: '#000000' }),
          layer(2, 'data.ghost-icon', { icon: 'globe', color: 'data.cyan' }),
          layer(3, 'data.line-chart', { dataRef: 'speed-record', color: 'data.purple', fill: true }),
          layer(4, 'data.number-ticker', { from: 0, to: 1_600_000, unit: 'km²', y: 1600 }),
          layer(5, 'data.pagination-dots', { count: 5, active: 2, color: 'data.green' }),
          layer(6, 'text.pill', { text: 'If Earth Had Sound', icon: 'sound' }),
          layer(7, 'text.number-badge', { text: '#1', x: 900, y: 400 }),
          layer(8, 'label.source-footnote', { dataRef: 'population', lang: 'pt-BR' }),
          layer(9, 'texture.grain', { seed: 3 }),
        ],
        transition: { kind: 'cut' },
      },
    ];
    return doc;
  };

  test('a layers scene with every F2 element validates and renders', () => {
    const result = validate(layersDoc());
    const errors = result.issues.filter((i) => i.severity === 'error');
    assert.deepEqual(errors, []);
    const html = mod.renderFrame(result.composition!, 89);
    const t = texts(html);
    assert.ok(t.includes('1.6M km²'), 'ticker ends on its value');
    assert.ok(t.includes('If Earth Had Sound'));
    assert.ok(t.includes('#1'));
    assert.ok(t.includes('Fonte: PLACEHOLDER — not a real source — PLACEHOLDER — not real data'));
    assert.match(html, /<canvas[^>]*width="540" height="960"/);
    assert.match(html, /viewBox="0 0 48 48"/);
  });

  test('the ticker starts at `from` and is visible from frame 0', () => {
    const html = mod.renderFrame(validate(layersDoc()).composition!, 0);
    assert.ok(texts(html).includes('0 km²'));
  });
});

describe('determinism lint over the F2 code', () => {
  test('elements and templates have no clock, randomness, timers, network or CSS transitions', () => {
    const findings = lintTree(join(packageRoot, 'src'), packageRoot).filter((f) => /src\/(elements|templates)\//.test(f.file));
    assert.deepEqual(findings, []);
  });
});
