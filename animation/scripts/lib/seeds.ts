// The variation sheet of a motion.pattern (sheet.ts --seeds): the same document drawn with several seeds, to choose by eye.
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { ExampleError } from './example-error.ts';

const ELEMENT = 'motion.pattern';
const isPattern = (layer: any): boolean => layer?.element?.id === ELEMENT;
const NONE = `--seeds troca a semente dos padrões, e este documento não tem camada ${ELEMENT}.`;

/** Seeds written by hand, in the order asked: the row of the sheet is the number to write in the document. */
export function parseSeeds(text: string): number[] {
  const seeds = text.split(',').map((part) => (/^\s*\d+\s*$/.test(part) ? Number(part) : Number.NaN));
  if (seeds.length > 12 || seeds.some((seed) => !Number.isSafeInteger(seed))) throw new ExampleError('--seeds é uma lista de até 12 números inteiros, como 1,2,3,4,5,6.');
  return [...new Set(seeds)];
}

/** The document with this seed in every pattern. The validator still decides if the seed is good. */
export function withSeed(document: any, seed: number): any {
  let changed = 0;
  const scenes = document.scenes?.map((scene: any) => ({
    ...scene,
    ...(Array.isArray(scene.layers) && {
      layers: scene.layers.map((layer: any) => {
        if (!isPattern(layer)) return layer;
        changed++;
        return { ...layer, props: { ...layer.props, rule: { ...layer.props?.rule, seed } } };
      }),
    }),
  }));
  if (changed === 0) throw new ExampleError(NONE);
  return { ...document, scenes };
}

/** Three moments of the first pattern: arriving, halfway and its last frame. */
export function patternMoments(composition: ResolvedComposition): number[] {
  for (const scene of composition.scenes) {
    const layer = 'layers' in scene ? scene.layers?.find(isPattern) : undefined;
    if (!layer) continue;
    const last = layer.endFrame - layer.startFrame - 1;
    return [...new Set([0.2, 0.5, 1].map((part) => scene.startFrame + layer.startFrame + Math.round(last * part)))];
  }
  throw new ExampleError(NONE);
}
