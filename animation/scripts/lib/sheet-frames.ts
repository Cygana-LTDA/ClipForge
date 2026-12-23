// What a sheet shows, decided from the document alone (no browser).
import { ExampleError } from './example-error.ts';
import { CLIENTS } from '../../src/elements/character/client/manifest.ts';

/** Up to nine frames spread over the piece, with the first and the last. */
export function spreadFrames(durationFrames: number, count = 9): number[] {
  const last = durationFrames - 1;
  const steps = Math.min(count, durationFrames) - 1;
  return steps <= 0 ? [0] : Array.from({ length: steps + 1 }, (_, i) => Math.round((i * last) / steps));
}

export function parseFrames(text: string): number[] {
  const frames = text.split(',').map((item) => Number(item.trim() === '' ? Number.NaN : item));
  if (!frames.every((frame) => Number.isInteger(frame) && frame >= 0)) throw new ExampleError(`--frames precisa de quadros inteiros separados por vírgula, como 0,30,60 (recebi "${text}").`);
  return [...new Set(frames)].sort((a, b) => a - b);
}

export function checkFrames(frames: readonly number[], durationFrames: number): void {
  const outside = frames.filter((frame) => frame >= durationFrames);
  if (outside.length > 0) throw new ExampleError(`quadro(s) ${outside.join(', ')} fora do documento, que vai do 0 ao ${durationFrames - 1}.`);
}

interface ClientLayer {
  id: string;
  element: { id: string; version: number };
  startFrame: number;
  endFrame: number;
  props: Record<string, unknown>;
}

/** The first version of character.client that offers every client. A later one stays: it has props this one refuses. */
const CLIENT_VERSION = 2;

export interface ClientVariant {
  who: string;
  edit(document: any): any;
}

/**
 * The same document once per client: only who stands in the layer changes, so the scene, the pose and the caption can
 * be compared. `layerId` is needed only when the document has more than one client.
 */
export function clientVariants(document: { scenes?: { layers?: ClientLayer[] }[] }, layerId?: string): { scene: number; layer: number; variants: ClientVariant[] } {
  const found = (document.scenes ?? []).flatMap((scene, i) => (scene.layers ?? []).flatMap((layer, j) => (layer.element.id === 'character.client' && (layerId === undefined || layer.id === layerId) ? [{ i, j, id: layer.id }] : [])));
  if (found.length === 0) throw new ExampleError(layerId === undefined ? '--clients precisa de um documento com uma camada character.client.' : `nenhuma camada character.client com o id ${layerId}.`);
  if (found.length > 1) throw new ExampleError(`o documento tem ${found.length} camadas character.client; escolha uma com --layer <id>:\n${found.map(({ id }) => `  ${id}`).join('\n')}`);
  const [{ i, j }] = found;
  const variants = CLIENTS.map((who): ClientVariant => ({
    who,
    edit(original) {
      const copy = structuredClone(original);
      const layer = copy.scenes[i].layers[j] as ClientLayer;
      layer.element.version = Math.max(layer.element.version, CLIENT_VERSION);
      layer.props.who = who;
      return copy;
    },
  }));
  return { scene: i, layer: j, variants };
}
