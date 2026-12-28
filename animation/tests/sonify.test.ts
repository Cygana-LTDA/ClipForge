// Sonify score (src/audio/sonify.ts): the shared parity fixture that the C#
// synthesizer must also reproduce, and the properties the mapping relies on.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { sonifyLevels, sonifyScore } from '../src/audio/sonify.ts';
import { HOLD_FRAMES } from '../src/templates/data-sound/timing.ts';
import { validateDocument } from '../src/validate/document.ts';
import { packageRoot } from './helpers/fixtures.ts';
import { asComposition, loadSonifyFixture } from './helpers/sonify-fixture.ts';

describe('Sonify score', () => {
  test('reproduz a fixture de paridade com o C# (fixtures/sonify/score.json)', () => {
    const fixture = loadSonifyFixture();
    for (const { scale, segments } of fixture.cases) {
      assert.deepEqual(sonifyScore(asComposition(fixture), scale), segments, 'escala ' + scale);
    }
  });

  test('a demo v2 com Sonify resolve sonify e o score segue as fatias da sequência', () => {
    const manifest = JSON.parse(generateManifestText());
    const pixel = manifest.brands.find((b: { id: string }) => b.id === 'pixel');
    const result = validateDocument(readFileSync(join(packageRoot, 'examples', 'data-sound-demo-sonify.json'), 'utf8'), {
      manifest,
      transcripts: [],
      narrations: [],
      assets: [],
      fonts: pixel.fonts.map((f: { file: string; sha256: string }) => ({ file: f.file, sha256: f.sha256 })),
    });
    assert.deepEqual(result.issues, []);
    const composition = result.composition!;
    assert.equal(composition.version, 2);
    assert.deepEqual(composition.sonify, { mode: 'pitch', scale: 'series', waveform: 'triangle', minHz: 220, maxHz: 880, volume: 0.5 });
    const segments = sonifyScore(composition);
    assert.deepEqual(segments.map((s) => [s.startFrame, s.endFrame]), [[0, 120], [120, 240], [240, 360], [360, 480], [480, 600], [600, 720]]);
    const fixture = loadSonifyFixture();
    assert.deepEqual(segments, fixture.cases.find((c) => c.scale === 'series')!.segments.slice(0, 6));
  });

  test('a v3, que só muda as cores, soa como a v2', () => {
    const composition = asComposition(loadSonifyFixture());
    const v3 = { ...composition, scenes: composition.scenes.map((scene) => (scene.kind === 'template' ? { ...scene, template: { ...scene.template, version: 3 } } : scene)) };
    assert.deepEqual(sonifyScore(v3), sonifyScore(composition));
  });

  test('series: o tom sobe com o dado; screen: a série que só sobe fica no topo', () => {
    const rising: [number, number][] = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5]];
    const series = sonifyLevels(rising, 'linear', 90, 'series');
    const screen = sonifyLevels(rising, 'linear', 90, 'screen');
    for (let i = 1; i < series.length; i++) assert.ok(series[i] >= series[i - 1], 'series não decresce no quadro ' + i);
    assert.ok(series[0] < 0.5, 'começa embaixo: ' + series[0]);
    assert.equal(series.at(-1), 1);
    // The running-max rescale keeps the head at the top while the series only rises.
    assert.ok(screen.slice(HOLD_FRAMES).every((level) => level > 0.99), 'screen fica no topo');
    // A falling series in either scale ends below its start.
    const falling: [number, number][] = [[0, 5], [1, 1]];
    for (const scale of ['series', 'screen'] as const) {
      const levels = sonifyLevels(falling, 'linear', 60, scale);
      assert.ok(levels.at(-1)! < levels[0], scale);
      assert.ok(levels.every((l) => l >= 0 && l <= 1), scale + ' em [0, 1]');
    }
  });

  test('range: uma queda curta usa todo o tom, que na escala series quase não se mexe', () => {
    const uptime: [number, number][] = [[0, 99.9], [1, 98.1], [2, 99.8]];
    const spread = (scale: 'series' | 'range') => { const levels = sonifyLevels(uptime, 'linear', 90, scale); return Math.max(...levels) - Math.min(...levels); };
    assert.ok(spread('series') < 0.05, String(spread('series')));
    assert.ok(spread('range') > 0.95, String(spread('range')));
  });

  test('cada cena com o seu som: a escala é a da cena, e as outras seguem o documento', () => {
    const composition = asComposition(loadSonifyFixture());
    const [first, , last] = composition.scenes;
    const sound = { mode: 'pitch', waveform: 'sine', minHz: 220, maxHz: 880, volume: 0.5 } as const;
    const mixed = { ...composition, sonify: { ...sound, scale: 'series' as const, scenes: [{ scene: last.id.toUpperCase(), ...sound, scale: 'range' as const }] } };
    const of = (segments: ReturnType<typeof sonifyScore>, id: string) => segments.filter(({ sceneId }) => sceneId === id);
    assert.deepEqual(of(sonifyScore(mixed), first.id), of(sonifyScore(composition, 'series'), first.id));
    assert.deepEqual(of(sonifyScore(mixed), last.id), of(sonifyScore(composition, 'range'), last.id));
    assert.deepEqual(sonifyScore(mixed, 'screen'), sonifyScore(composition, 'screen'), 'uma escala pedida vale para todas');
  });

  test('cenas sem DataSound não entram no score', () => {
    const composition = asComposition({
      note: '',
      cases: [],
      composition: {
        durationFrames: 90,
        data: [],
        scenes: [{ id: 'x', kind: 'template', template: { id: 'basic.title-card', version: 1 }, startFrame: 0, durationFrames: 90, props: {} }],
      },
    });
    assert.deepEqual(sonifyScore(composition, 'series'), []);
  });
});
