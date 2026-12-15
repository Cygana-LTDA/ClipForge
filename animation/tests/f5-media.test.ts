// F5 media, text and composition elements and the keyword-pill / curiosity / story.* templates: pure logic,
// examples validated against the real manifest and static renders (no browser; pixels are the golden suites').
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { arrowGeometry, arrowProgress, headScaleAt } from '../src/elements/diagram/arrow/geometry.ts';
import { chevronOpacity } from '../src/elements/label/speed-badge/pulse.ts';
import { clampFocus, kenBurnsState, kenBurnsTransform, KEN_BURNS_DEFAULTS, pickVideoFrame, videoFrameUrl } from '../src/elements/media/motion.ts';
import { bandEntrance, bandFontSize, bandText } from '../src/elements/text/title-band/band.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { hookBrightness, hookTokens, shade } from '../src/templates/keyword-pill/hook.ts';
import { ctaStart } from '../src/templates/curiosity/layout.ts';
import { factSlots, revealState, stampLabel, stampState } from '../src/templates/story/timing.ts';
import type { RenderEnvironment } from '../src/runtime/environment.tsx';
import { importTsx } from './helpers/bundle.ts';
import { exampleAssets } from './helpers/example-assets.ts';
import { validateExample } from './helpers/example-context.ts';

const close = (a: number, b: number, eps = 1e-9) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);

describe('Ken Burns', () => {
  const p = { ...KEN_BURNS_DEFAULTS, zoomFrom: 1, zoomTo: 1.5, fromX: 40, toX: 60 };
  test('goes from the first to the last frame and holds outside', () => {
    assert.equal(kenBurnsState(0, 91, p, 1080, 1920).scale, 1);
    close(kenBurnsState(90, 91, p, 1080, 1920).scale, 1.5);
    close(kenBurnsState(500, 91, p, 1080, 1920).scale, 1.5);
    assert.equal(kenBurnsState(-5, 91, p, 1080, 1920).scale, 1);
  });
  test('is a pure function of the frame (any seek order)', () => {
    const forward = [0, 30, 60].map((f) => kenBurnsTransform(kenBurnsState(f, 91, p, 1080, 1920)));
    const reverse = [60, 30, 0].map((f) => kenBurnsTransform(kenBurnsState(f, 91, p, 1080, 1920))).reverse();
    assert.deepEqual(forward, reverse);
  });
  test('the focus never exposes the background', () => {
    close(clampFocus(0, 2), 0.25);
    close(clampFocus(1, 2), 0.75);
    assert.equal(clampFocus(0.1, 1), 0.5, 'zoom 1 cannot pan');
    const s = kenBurnsState(0, 30, { ...p, zoomFrom: 1, fromX: 0, fromY: 100 }, 1080, 1920);
    assert.equal(s.tx + 0, 0);
  });
  test('a one-frame duration stays at the start', () => {
    assert.equal(kenBurnsState(0, 1, p, 1080, 1920).scale, 1);
  });
});

describe('video frames', () => {
  const frames = { count: 120, fps: 30 };
  test('real speed from startSeconds, composition frame 0 = source start', () => {
    assert.deepEqual(pickVideoFrame(0, 0, frames, 30, true), { index: 0, held: false });
    assert.deepEqual(pickVideoFrame(15, 1, frames, 30, true), { index: 45, held: false });
  });
  test('loop wraps, otherwise the last frame is held', () => {
    assert.equal(pickVideoFrame(130, 0, frames, 30, true).index, 10);
    assert.deepEqual(pickVideoFrame(130, 0, frames, 30, false), { index: 119, held: true });
  });
  test('the URL replaces the %06d token', () => {
    assert.equal(videoFrameUrl({ urlPattern: 'file:///w/video-0/f-%06d.jpg' }, 42), 'file:///w/video-0/f-000042.jpg');
  });
});

describe('F5 element helpers', () => {
  test('title band: uppercase pt-BR, size by length, entrance', () => {
    assert.equal(bandText(' você sabia? '), 'VOCÊ SABIA?');
    assert.deepEqual([bandFontSize('x'.repeat(10)), bandFontSize('x'.repeat(30)), bandFontSize('x'.repeat(48))], [64, 56, 48]);
    assert.deepEqual(bandEntrance(0, 0), { opacity: 1, dy: 0 });
    assert.equal(bandEntrance(0, 8).opacity, 0);
    assert.equal(bandEntrance(8, 8).dy, 0);
  });
  test('speed badge chevrons stay between 0.3 and 1 and repeat every 18 frames', () => {
    for (let f = -20; f < 60; f++) {
      const o = chevronOpacity(f, 1);
      assert.ok(o >= 0.3 - 1e-9 && o <= 1 + 1e-9);
      close(o, chevronOpacity(f + 18, 1));
    }
  });
  test('arrow: draws from the tail, head pops at the end, zero length is defined', () => {
    assert.equal(arrowProgress(0, 10), 0);
    assert.equal(arrowProgress(10, 10), 1);
    assert.equal(arrowProgress(0, 0), 1);
    assert.equal(headScaleAt(5, 10), 0);
    assert.ok(headScaleAt(14, 10) > 0.9);
    const g = arrowGeometry(0, 0, 100, 0, 16, 1, 1);
    assert.equal(g.tipX, 100);
    assert.equal(g.tipY, 0);
    assert.ok(g.shaftX < 100 && g.shaftX > 100 - 42);
    assert.doesNotThrow(() => arrowGeometry(5, 5, 5, 5, 16, 1, 1));
    assert.equal(arrowGeometry(0, 0, 100, 0, 16, 0.5, 0).head.split(' ')[0], '50.00,0.00');
  });
});

describe('F5 template helpers', () => {
  test('hook tokens: one token per plain word, ONE token per keyword, breaks kept', () => {
    assert.deepEqual(hookTokens('E se o [[calor do sol]] sumisse?\nVeja'), [
      { kind: 'word', text: 'E', keyword: false },
      { kind: 'word', text: 'se', keyword: false },
      { kind: 'word', text: 'o', keyword: false },
      { kind: 'word', text: 'calor do sol', keyword: true },
      { kind: 'word', text: 'sumisse?', keyword: false },
      { kind: 'break' },
      { kind: 'word', text: 'Veja', keyword: false },
    ]);
    assert.deepEqual(hookTokens('sem [[ marcador'), [{ kind: 'word', text: 'sem', keyword: false }, { kind: 'word', text: '[[', keyword: false }, { kind: 'word', text: 'marcador', keyword: false }]);
  });
  test('hook darkens after showFrames down to dimTo, with opaque colors', () => {
    assert.equal(hookBrightness(74, 75, 12, 40), 1);
    close(hookBrightness(87, 75, 12, 40), 0.4);
    close(hookBrightness(500, 75, 12, 40), 0.4);
    assert.equal(shade('#FFFFFF', 0.5), '#808080');
    assert.equal(shade('#BE1622', 1), '#BE1622');
    assert.equal(shade('#BE1622', 0), '#000000');
  });
  test('story: reveal swaps the hook, stamp slams, facts split the scene exactly', () => {
    assert.equal(revealState(59, 60).revealOpacity, 0);
    assert.equal(revealState(59, 60).hookOpacity, 1);
    assert.equal(revealState(66, 60).hookOpacity, 0);
    assert.equal(revealState(66, 60).revealOpacity, 1);
    assert.equal(stampState(44, 45).opacity, 0);
    assert.equal(stampState(51, 45).scale, 1);
    assert.equal(stampLabel('myth', undefined), 'FALSO');
    assert.equal(stampLabel('truth', undefined), 'VERDADE');
    assert.equal(stampLabel('myth', 'MITO'), 'MITO');
    const slots = factSlots(401, 3);
    assert.equal(slots[0].from, 0);
    assert.equal(slots.reduce((sum, s) => sum + s.durationInFrames, 0), 401);
    slots.slice(1).forEach((s, i) => assert.equal(s.from, slots[i].from + slots[i].durationInFrames));
  });
  test('curiosity CTA: the prop, or the last 75 frames', () => {
    assert.equal(ctaStart(10, 300), 10);
    assert.equal(ctaStart(undefined, 300), 225);
    assert.equal(ctaStart(undefined, 40), 0);
  });
});

describe('F5 examples', () => {
  let manifest: AnimationManifest;
  let mod: { renderWithAssets(c: ResolvedComposition, frame: number, assets: RenderEnvironment['assets']): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    mod = await importTsx('tests/helpers/media-render-entry.tsx');
  });
  const assets = (): RenderEnvironment['assets'] =>
    Object.fromEntries(
      exampleAssets().map((a) => [
        a.assetId,
        a.kind === 'image'
          ? { kind: 'image' as const, url: `file:///placeholder/${a.file}` }
          : { kind: 'video' as const, url: 'file:///placeholder/clip.mp4', frames: { urlPattern: 'file:///placeholder/video-0/f-%06d.jpg', count: 120, fps: 30 } },
      ]),
    );

  for (const name of ['keyword-pill-demo.json', 'curiosity-demo.json', 'narrative-demo.json']) {
    test(`${name} validates with no issues`, () => {
      const result = validateExample(manifest, name);
      assert.deepEqual(result.issues, []);
      assert.ok(result.composition);
    });
  }

  test('keyword-pill: hook with the pill, caption in pill mode, the B-roll image and the video frame of the frame', () => {
    const composition = validateExample(manifest, 'keyword-pill-demo.json').composition!;
    const first = mod.renderWithAssets(composition, 20, assets());
    assert.match(first, /oceano/);
    assert.match(first, /placeholder\/placeholder-ocean\.jpg/);
    assert.match(first, /data-cf-text="\/hook\/text"/);
    // Scene 2 starts at 101 and plays the video: frame 130 is video frame 29 (frame − 101).
    const video = mod.renderWithAssets(composition, 130, assets());
    assert.match(video, /video-0\/f-000029\.jpg/);
    assert.doesNotMatch(video, /data-cf-text="\/hook\/text"/, 'the hook belongs to scene 1');
    assert.match(mod.renderWithAssets(composition, 131, assets()), /video-0\/f-000030\.jpg/);
  });

  test('media.video without extracted frames fails loudly instead of drawing nothing', () => {
    const composition = validateExample(manifest, 'keyword-pill-demo.json').composition!;
    const bare = assets();
    for (const asset of Object.values(bare)) delete asset.frames;
    assert.throws(() => mod.renderWithAssets(composition, 130, bare), /runtime\.render_failed: o vídeo .* não tem quadros extraídos/);
  });

  test('curiosity: annotations appear at their frame', () => {
    const composition = validateExample(manifest, 'curiosity-demo.json').composition!;
    const early = mod.renderWithAssets(composition, 5, assets());
    const late = mod.renderWithAssets(composition, 40, assets());
    assert.doesNotMatch(early, /AO VIVO/);
    assert.match(late, /AO VIVO/);
    assert.match(late, /2×/);
    assert.match(late, /VOCÊ SABIA\? O SOM DO OCEANO/);
    const cta = mod.renderWithAssets(composition, 270, assets());
    assert.match(cta, /COMENTA/);
    assert.match(cta, /OCEANO/);
    assert.match(cta, /@clipforge/);
  });

  test('story: stamp and countdown badge', () => {
    const composition = validateExample(manifest, 'narrative-demo.json').composition!;
    assert.match(mod.renderWithAssets(composition, 450 + 60, assets()), />VERDADE</);
    assert.doesNotMatch(mod.renderWithAssets(composition, 450 + 10, assets()), />VERDADE</);
    assert.match(mod.renderWithAssets(composition, 160, assets()), />3</);
    assert.match(mod.renderWithAssets(composition, 570 + 130, assets()), /FATO 2\/2/);
  });
});
