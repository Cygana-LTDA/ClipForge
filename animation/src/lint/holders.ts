/** Which layers of a scene draw another one inside them, read from the document alone (docs/index.html#animacao-runtime). */
import type { ResolvedLayer, ResolvedLayersScene } from '../composition/types.ts';

/** Any prop that says the id of the layer names it: an id is a UUID. A link says one too, but only follows it (time/link.ts). */
function names(value: unknown, id: string): boolean {
  if (typeof value === 'string') return value.toLowerCase() === id;
  return typeof value === 'object' && value !== null && !('link' in value) && Object.values(value).some((inner) => names(inner, id));
}

export function holdersOf(scene: Pick<ResolvedLayersScene, 'layers'>, { id }: Pick<ResolvedLayer, 'id'>): ResolvedLayer[] {
  return scene.layers.filter((layer) => layer.id !== id && names(layer.props, id.toLowerCase()));
}

/** The holders and the holders of them, once each: a group inside a group. */
export function allHoldersOf(scene: ResolvedLayersScene, layer: Pick<ResolvedLayer, 'id'>): ResolvedLayer[] {
  const found = new Set<ResolvedLayer>();
  const pending = [layer];
  while (pending.length > 0) {
    for (const holder of holdersOf(scene, pending.pop()!)) {
      if (!found.has(holder)) pending.push(holder);
      found.add(holder);
    }
  }
  return [...found];
}
