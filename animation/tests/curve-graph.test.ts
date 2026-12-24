// The picture of a movement (`npm run curves`): which layer it answers for, its numbers and what it says in words. How it
// looks is checked by eye.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { describeModifiers, describeStretch, graphHtml, layerGraph, speedAt } from '../scripts/lib/curve-graph.ts';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { resolveTrack, type TrackPoint } from '../src/time/track.ts';
import { validateExample } from './helpers/example-context.ts';

const stretch = (curve: string, from = 0, to = 300, frames = 30): [TrackPoint, TrackPoint] => {
  const { track } = resolveTrack({ points: [{ frame: 0, value: from, curve }, { frame: frames, value: to }] }, { durationFrames: 60 });
  assert.equal(track?.kind, 'points');
  return (track as { points: [TrackPoint, TrackPoint] }).points;
};
const manifestOnly = { elements: [] } as unknown as AnimationManifest;
const PX = { title: 'Lugar', unit: ' px', factor: 1 };

describe('picture of a movement', () => {
  let manifest: AnimationManifest;
  let composition: ResolvedComposition;
  before(() => {
    manifest = JSON.parse(generateManifestText());
    composition = validateExample(manifest, 'move-demo.json').composition!;
  });

  test('a moved layer and its motion.move give the same picture', () => {
    const scene = composition.scenes[0];
    assert.equal(scene.kind, 'layers');
    const layers = scene.kind === 'layers' ? scene.layers : [];
    const host = layers.findIndex((layer) => layer.element.id === 'motion.move');
    const content = layers.find((layer) => layer.id === layers[host].props.content)!;
    const drawn = (asked: string) => graphHtml([layerGraph(composition, manifest, asked)], manifest, composition.fps);
    assert.equal(drawn(content.id.toUpperCase()), drawn(`0/${host}`));
  });

  test('the example with and without rhythm is valid, and each pair takes the same time', () => {
    const result = validateExample(manifest, 'rhythm-demo.json');
    assert.deepEqual(result.issues, []);
    for (const scene of result.composition!.scenes) {
      const moves = scene.kind === 'layers' ? scene.layers.filter((layer) => layer.element.id === 'motion.move').slice(-2) : [];
      const [plain, rhythm] = moves.map(({ props: { content, pivotY, ...props } }) => JSON.stringify(props).replace(/speed\([^)]*\)/g, 'linear'));
      assert.equal(plain, rhythm, scene.name);
    }
  });

  test('says seconds, frames and the word of a point', () => {
    const graph = layerGraph(composition, manifest, '0/3=Texto <de> teste');
    assert.equal(graph.heading, 'Texto <de> teste');
    const html = graphHtml([graph], manifest, composition.fps);
    for (const text of ['1,20 s', 'quadro 36', '«guia»', '160 px', 'Velocidade', 'Texto &lt;de> teste', 'freia até parar']) assert.ok(html.includes(text), text);
    assert.doesNotMatch(html, /NaN|undefined|Infinity/);
  });

  test('an unknown layer, or one that does not move, is refused with what exists', () => {
    assert.throws(() => layerGraph(composition, manifest, '9/9'), (error: Error) => error instanceof ExampleError && error.message.includes('0/0 (texture.brand-ground)'));
    assert.throws(() => layerGraph(composition, manifest, '0/0'), /não tem valor que mude/);
  });

  test('the speed is per second, and braking ends at zero', () => {
    assert.ok(Math.abs(speedAt(...stretch('linear'), 15, 30) - 300) < 1e-6);
    const [from, to] = stretch('ease-out');
    assert.ok(speedAt(from, to, 0, 30) > 850 && speedAt(from, to, 30, 30) < 1);
    assert.equal(speedAt(...stretch('hold'), 30, 30), 0);
  });

  test('what repeats or wobbles is drawn whole and told in plain words', () => {
    const wobble = { amount: 6, hz: 0.5, smooth: 0.8, seed: 7 };
    const { track } = resolveTrack({ points: [{ frame: 0, value: -8, curve: 'ease-in-out' }, { frame: 15, value: 8 }], repeat: { mode: 'ping-pong', finish: 'lap' }, wobble }, { durationFrames: 90 });
    assert.deepEqual(describeModifiers(track!, 30, PX), ['Vai e volta e para no fim da última volta que cabe. Cada passada dura 0,50 s.',
      'Treme até 6 px para cada lado, umas 0,5 vezes por segundo, macio. É um sorteio que se repete igual em todo vídeo.']);
    const { track: still } = resolveTrack({ value: 0, wobble }, { durationFrames: 90 });
    const graphs = [track!, still!].map((one) => ({ heading: 'Placa', start: 0, durationFrames: 90, words: new Map(), tracks: [{ prop: 'x', track: one }] }));
    const html = graphHtml(graphs, manifestOnly, 30);
    assert.match(html, /Vai e volta/);
    assert.doesNotMatch(html, /NaN|undefined|Infinity/);
  });

  test('each curve in plain words', () => {
    const say = (curve: string) => describeStretch(...stretch(curve), 30, PX);
    assert.equal(say('speed(0.1,0.4)'), 'Vai de 0 px a 300 px em 1 s: acelera durante 0,10 s e freia nos últimos 0,60 s.');
    assert.equal(say('speed(0.7,1)'), 'Vai de 0 px a 300 px em 1 s: acelera durante 0,70 s e termina na maior velocidade.');
    assert.equal(say('elastic(1,0.08)'), 'Vai de 0 px a 300 px em 1 s: chega depressa, passa do ponto e volta (324 px) e assenta.');
    assert.equal(say('bounce(2,0.25)'), 'Vai de 0 px a 300 px em 1 s: cai cada vez mais depressa e bate no fim aos 0,40 s; pula 2 vezes, cada uma menor (até 225 px e 281 px).');
    assert.match(say('hold'), /salta para 300 px/);
    assert.match(say('bezier(0.3,1.5,0.6,1)'), /passa até 3\d\d px e volta/);
    assert.equal(describeStretch(...stretch('linear', 5, 5), 30, PX), 'Fica parado em 5 px.');
  });
});
