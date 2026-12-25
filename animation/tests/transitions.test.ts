// Scene transitions (docs/index.html#animacao-documento, #animacao-runtime): the drawing, what each side shows and what
// the static lint says. The pixels (equal to the hard cut before and after, exact sum of a fade) are checked in the
// browser by tests/golden/transitions.ts; the contract, by the shared fixtures v2-transition*.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { sampleFrames } from '../scripts/lint-example.ts';
import { TRANSITION_CURVES, TRANSITION_DIRECTIONS, TRANSITION_KINDS, type AnimatedTransition, type ResolvedComposition, type ResolvedScene, type Transition } from '../src/composition/types.ts';
import { transitionIssues } from '../src/lint/transition.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import type { RenderEnvironment } from '../src/runtime/environment.tsx';
import { transitionSides } from '../src/runtime/transitions.ts';
import { importTsx } from './helpers/bundle.ts';
import { exampleAssets, exampleImagePath } from './helpers/example-assets.ts';
import { validateExample } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
const EXAMPLES = readdirSync(join(packageRoot, 'examples')).filter((name) => name.endsWith('.json'));

let mod: { renderWithAssets(composition: ResolvedComposition, frame: number, assets: RenderEnvironment['assets']): string };
const assets: RenderEnvironment['assets'] = {};
before(async () => {
  mod = await importTsx('tests/helpers/media-render-entry.tsx');
  for (const asset of exampleAssets()) {
    if (asset.kind === 'video') assets[asset.assetId] = { kind: 'video', url: 'video.mp4', frames: { urlPattern: 'video/f-%06d.jpg', count: 9000, fps: 30 } };
    else if (asset.kind === 'lottie') assets[asset.assetId] = { kind: 'lottie', url: 'a.json', data: JSON.parse(readFileSync(exampleImagePath(asset), 'utf8')) };
    else assets[asset.assetId] = { kind: 'image', url: `${asset.assetId}.jpg` };
  }
});

function example(name: string): ResolvedComposition {
  const result = validateExample(manifest, name);
  assert.ok(result.composition, `${name}: ${JSON.stringify(result.issues)}`);
  return result.composition;
}

const render = (composition: ResolvedComposition, frame: number) => mod.renderWithAssets(composition, frame, assets);
const fade = (durationFrames: number): Transition => ({ kind: 'fade', durationFrames, curve: 'linear' });
const withTransitions = (composition: ResolvedComposition, transition: (scene: ResolvedScene, i: number) => Transition): ResolvedComposition => ({
  ...composition,
  scenes: composition.scenes.map((scene, i) => ({ ...scene, transition: transition(scene, i) })),
});
const cutsOnly = (composition: ResolvedComposition) => withTransitions(composition, () => ({ kind: 'cut' }));
/** The scene markup, from its own wrapper on. */
const sides = (html: string) => html.split(/(?=<div data-cf-scene=)/).slice(1);

describe('drawing of a transition', () => {
  const animated: AnimatedTransition[] = TRANSITION_KINDS.filter((kind) => kind !== 'cut').flatMap((kind) =>
    TRANSITION_CURVES.flatMap((curve) => TRANSITION_DIRECTIONS.map((direction) => ({ kind, durationFrames: 12, curve, direction }) as AnimatedTransition)));

  test('covers exactly the first frames of the scene, and only when it is not a cut', () => {
    assert.equal(transitionSides({ kind: 'cut' }, 0, 1080, 1920), null);
    for (const transition of animated) {
      for (let frame = 0; frame < 12; frame++) assert.ok(transitionSides(transition, frame, 1080, 1920), `${transition.kind} ${frame}`);
      assert.equal(transitionSides(transition, 12, 1080, 1920), null);
    }
  });

  test('a fade weighs the two sides so that they add up to one, always inside (0, 1)', () => {
    for (const curve of TRANSITION_CURVES) {
      let previous = 0;
      for (let frame = 0; frame < 45; frame++) {
        const { stage, outgoing, incoming } = transitionSides({ kind: 'fade', durationFrames: 45, curve }, frame, 1080, 1920)!;
        const p = incoming.opacity as number;
        assert.ok(p > previous && p < 1, `${curve} ${frame}: ${p}`);
        assert.ok(Math.abs((outgoing.opacity as number) + p - 1) < 1e-12);
        assert.equal(incoming.mixBlendMode, 'plus-lighter');
        assert.equal(stage?.isolation, 'isolate');
        previous = p;
      }
    }
  });

  test('the edges of the moving kinds are whole pixels in the delivery and in the draft, and leave no gap', () => {
    const pixels = (style: unknown) => [...String(style ?? '').matchAll(/(-?\d+(?:\.\d+)?)(?:px|(?=[,) ]))/g)].map((match) => Number(match[1]));
    const total = (style: unknown) => pixels(style).reduce((sum, value) => sum + Math.abs(value), 0);
    for (const transition of animated.filter(({ kind }) => kind !== 'fade' && kind !== 'zoom')) {
      const size = transition.direction === 'left' || transition.direction === 'right' ? 1080 : 1920;
      for (let frame = 0; frame < 12; frame++) {
        const { outgoing, incoming } = transitionSides(transition, frame, 1080, 1920)!;
        const label = `${transition.kind} ${transition.direction} ${transition.curve} ${frame}`;
        for (const value of [outgoing.clipPath, outgoing.transform, incoming.clipPath, incoming.transform].flatMap(pixels)) assert.equal(Math.abs(value % 3), 0, label);
        // What the incoming side has not covered yet is what is left of the outgoing one.
        const left = total(incoming.clipPath) + total(incoming.transform);
        assert.equal(size - total(outgoing.clipPath) - total(outgoing.transform), left, label);
      }
    }
  });
});

describe('<Composition> with transitions', () => {
  test('a document with cuts only is drawn exactly as before transitions existed', () => {
    const composition = cutsOnly(example('transitions-demo.json'));
    for (const scene of composition.scenes) {
      const html = render(composition, scene.startFrame);
      assert.doesNotMatch(html, /data-cf-transition/);
      assert.match(html, /<div data-cf-root[^>]*><div data-cf-scene=/, 'the scene is the direct child of the root');
      assert.equal(sides(html).length, 1);
    }
  });

  test('outside the transitions the scene is the one of the hard cut, inside its wrapper', () => {
    const moving = example('transitions-demo.json');
    const cut = cutsOnly(moving);
    // useId depends on the depth of the tree; the ids only have to be consistent.
    const plain = (html: string) => sides(html)[0].replace(/(?:<\/div>)+$/, '').replace(/_R_\w*?_/g, 'ID');
    for (const scene of moving.scenes) {
      const covered = scene.transition.kind === 'cut' ? 0 : scene.transition.durationFrames;
      for (const frame of [scene.startFrame + covered, scene.endFrame - 1]) {
        const html = render(moving, frame);
        assert.equal(sides(html).length, 1, `quadro ${frame}`);
        assert.doesNotMatch(html, /data-cf-transition/);
        assert.equal(plain(html), plain(render(cut, frame)), `quadro ${frame}`);
      }
    }
  });

  test('during a transition the previous scene stays on its last frame, under the one that comes in', () => {
    const composition = example('transitions-demo.json');
    composition.scenes.forEach((scene, i) => {
      if (scene.transition.kind === 'cut') return;
      const outgoing = composition.scenes[i - 1];
      for (const step of [0, scene.transition.durationFrames - 1]) {
        const html = render(composition, scene.startFrame + step);
        assert.match(html, new RegExp(`data-cf-transition="${scene.transition.kind}"`));
        const [a, b, ...more] = sides(html);
        assert.equal(more.length, 0);
        assert.ok(a.startsWith(`<div data-cf-scene="${outgoing.id}" data-cf-local-frame="${outgoing.durationFrames - 1}"`), a.slice(0, 120));
        assert.ok(b.startsWith(`<div data-cf-scene="${scene.id}" data-cf-local-frame="${step}"`), b.slice(0, 120));
      }
    });
    // Same file as the last frame of the scene: nothing new to decode while it waits.
    const videoFrame = (html: string) => /video\/f-\d+\.jpg/.exec(html)?.[0];
    const last = videoFrame(render(composition, composition.scenes[0].endFrame - 1));
    assert.ok(last);
    for (let step = 0; step < 10; step++) assert.equal(videoFrame(render(composition, composition.scenes[1].startFrame + step)), last);
  });

  test('the outgoing scene has no caption, whatever draws it', () => {
    const caption = /data-cf-role="caption"/;
    let withCaption = 0;
    for (const name of EXAMPLES) {
      const base = example(name);
      if (!base.words) continue;
      const cut = cutsOnly(base);
      const moving = withTransitions(base, (scene, i) => (i === 0 || scene.durationFrames <= 4 ? { kind: 'cut' } : fade(4)));
      base.scenes.forEach((scene, i) => {
        if (moving.scenes[i].transition.kind === 'cut') return;
        if (caption.test(render(cut, scene.startFrame - 1))) withCaption++;
        const [outgoing, incoming] = sides(render(moving, scene.startFrame + 2));
        assert.doesNotMatch(outgoing, caption, `${name}, cena ${i}`);
        assert.equal(caption.test(incoming), caption.test(render(cut, scene.startFrame + 2)), `${name}, cena ${i}: legenda da cena que entra`);
      });
    }
    assert.ok(withCaption >= 5, `só ${withCaption} cortes com legenda no último quadro: o teste não prova nada`);
  });

  test('no caption mode of any version survives in the outgoing scene', () => {
    const base = example('caption-modes-demo.json');
    const [first, second] = base.scenes;
    assert.ok(first.kind === 'layers' && second.kind === 'layers');
    for (const entry of manifest.elements.filter((element) => element.id === 'text.caption')) {
      const mode = entry.props.mode;
      const tones = 'tone' in entry.props ? [undefined, ...(entry.props.tone as { values: string[] }).values] : [undefined];
      assert.ok(mode.type === 'enum');
      for (const value of mode.values) {
        for (const tone of tones) {
          const template = first.layers.find((layer) => layer.element.id === 'text.caption')!;
          const props = { ...template.props, mode: value, ...(tone ? { tone } : {}) };
          const layer = { ...template, element: { id: entry.id, version: entry.version }, props, startFrame: 0, endFrame: first.durationFrames };
          const composition: ResolvedComposition = { ...base, scenes: [{ ...first, layers: [layer] }, { ...second, transition: fade(6) }, ...base.scenes.slice(2)] };
          const label = `v${entry.version} ${value} ${tone ?? ''}`;
          const said = Array.from({ length: first.durationFrames }, (_, frame) => render(composition, frame)).some((html) => /data-cf-role="caption"/.test(html));
          assert.ok(said, `${label}: aparece durante a cena`);
          assert.doesNotMatch(sides(render(composition, second.startFrame + 2))[0], /data-cf-role="caption"/, label);
        }
      }
    }
  });

  /** Points by word as frames: the same scene twice cannot be at the time of the same words both times. */
  const withWordsOnFrames = (scene: ResolvedScene, words: ResolvedComposition['words']): ResolvedScene => (scene.kind !== 'layers' ? scene : {
    ...scene,
    layers: scene.layers.map((layer) => ({
      ...layer,
      props: JSON.parse(JSON.stringify(layer.props), (_, value) => {
        if (typeof value?.word !== 'number' || !('value' in value)) return value;
        const { word, ...point } = value;
        return { frame: words![word].startFrame - scene.startFrame - layer.startFrame, ...point };
      }),
    })),
  });

  test('no id of one side can be used by the other, with the same scene on both', () => {
    let ids = 0;
    for (const name of EXAMPLES) {
      const base = example(name);
      for (const written of base.scenes) {
        if (written.durationFrames < 8) continue;
        const scene = withWordsOnFrames(written, base.words);
        const twin: ResolvedScene = { ...scene, id: `${scene.id.slice(0, -4)}ffff`, startFrame: scene.durationFrames, endFrame: 2 * scene.durationFrames, transition: fade(4) };
        const composition: ResolvedComposition = { ...base, durationFrames: twin.endFrame, scenes: [{ ...scene, startFrame: 0, endFrame: scene.durationFrames, transition: { kind: 'cut' } }, twin] };
        const defined = new Map<string, string>();
        for (const match of render(composition, twin.startFrame + 3).matchAll(/<(\w+)[^>]*?\sid="([^"]+)"[^>]*>(?:.*?<\/\1>)?/gs)) {
          ids++;
          // The flags are named after the country: the same id is the same drawing.
          const twice = defined.get(match[2]);
          assert.ok(twice === undefined || (match[1] === 'symbol' && twice === match[0]), `${name}, cena ${scene.name}: id ${match[2]} repetido`);
          defined.set(match[2], match[0]);
        }
      }
    }
    assert.ok(ids > 30, `só ${ids} ids: o teste não prova nada`);
  });
});

describe('static lint of the transitions', () => {
  const text = (value: string, startFrame: number, endFrame: number) => ({ id: value, element: { id: 'basic.text', version: 1 }, startFrame, endFrame, z: 0, props: { text: value } });
  const layers = (startFrame: number, durationFrames: number, transition: Transition, list: unknown[]) =>
    ({ id: String(startFrame), name: 'c', kind: 'layers', startFrame, endFrame: startFrame + durationFrames, durationFrames, timing: { durationFrames }, transition, layers: list }) as unknown as ResolvedScene;
  const compose = (scenes: ResolvedScene[], words: ResolvedComposition['words'] = null) => ({ fps: 30, words, scenes }) as unknown as ResolvedComposition;
  const found = (composition: ResolvedComposition) => transitionIssues(composition).map((issue) => [issue.severity, issue.code, issue.path, issue.frame]);

  test('warns about a text that can be read in the scene but not in what is left after the transition', () => {
    const five = 'um dois três quatro cinco';
    const scenes = (transition: Transition, list: unknown[]) => compose([layers(0, 30, { kind: 'cut' }, []), layers(30, 30, transition, list)]);
    assert.deepEqual(found(scenes(fade(20), [text(five, 0, 30)])), [['warning', 'lint.transition.reading_time', '/scenes/1/layers/0/props', 30]]);
    assert.deepEqual(found(scenes(fade(15), [text(five, 0, 30)])), [], '15 clear frames are enough for 5 words');
    assert.deepEqual(found(scenes({ kind: 'cut' }, [text(five, 0, 30)])), []);
    assert.deepEqual(found(scenes(fade(20), [text(five, 0, 18)])), [['warning', 'lint.transition.reading_time', '/scenes/1/layers/0/props', 30]], 'a layer the transition hides from start to end');
    assert.deepEqual(found(scenes(fade(20), [text(five, 0, 10)])), [], 'already too fast alone: text.reading_speed of the validator');
    assert.deepEqual(found(compose([layers(0, 30, { kind: 'cut' }, [text(five, 0, 30)]), layers(30, 30, fade(20), [text(five, 0, 30)])])), [], 'the previous scene already showed it');
  });

  test('warns about a word cue and a scene-frame event inside the transition, at their frame', () => {
    const words = [{ index: 7, text: 'agora', startFrame: 38, endFrame: 50 }, { index: 8, text: 'depois', startFrame: 42, endFrame: 60 }];
    const marker = (cueWord: number) => ({ id: 'm', element: { id: 'text.marker-highlight', version: 1 }, startFrame: 0, endFrame: 60, z: 0, props: { cueWord } });
    const scene = (cueWord: number) => compose([layers(0, 30, { kind: 'cut' }, []), layers(30, 60, fade(12), [marker(cueWord)])], words);
    assert.deepEqual(found(scene(7)), [['warning', 'lint.transition.event_covered', '/scenes/1/layers/0/props/cueWord', 38]]);
    assert.deepEqual(found(scene(8)), [], 'the first frame of the scene alone');
    const story = example('narrative-demo.json');
    const at = story.scenes.findIndex((item) => item.kind === 'template' && item.template.id === 'story.myth-truth');
    assert.ok(at > 0);
    const stamped = withTransitions(story, (_, i) => (i === at ? fade(45) : { kind: 'cut' }));
    const target = stamped.scenes[at];
    assert.ok(target.kind === 'template');
    target.props = { ...target.props, stampAt: 20 };
    assert.ok(found(stamped).some(([, code, path, frame]) => code === 'lint.transition.event_covered' && path === `/scenes/${at}/props/stampAt` && frame === target.startFrame + 20));
  });

  test('warns about a caption that is over before the scene is alone', () => {
    const words = [{ index: 0, text: 'Oi.', startFrame: 31, endFrame: 36 }, { index: 1, text: 'Tudo', startFrame: 45, endFrame: 60 }];
    const caption = { id: 'l', element: { id: 'text.caption', version: 1 }, startFrame: 0, endFrame: 60, z: 0, props: { mode: 'pill' } };
    assert.deepEqual(found(compose([layers(0, 30, { kind: 'cut' }, []), layers(30, 60, fade(12), [caption])], words)), [['warning', 'lint.transition.reading_time', '/scenes/1/layers/0/props', 31]]);
    assert.deepEqual(found(compose([layers(0, 30, { kind: 'cut' }, []), layers(30, 60, fade(4), [caption])], words)), []);
  });

  test('the example has no warning, and the layout lint measures the first frame each scene is alone', () => {
    const composition = example('transitions-demo.json');
    assert.deepEqual(transitionIssues(composition), []);
    const frames = sampleFrames(composition);
    for (const { startFrame, transition } of composition.scenes) if (transition.kind !== 'cut') assert.ok(frames.includes(startFrame + transition.durationFrames));
  });
});
