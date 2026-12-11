/**
 * Component registry: maps `${id}@${version}` to the React component compiled
 * into the bundle. The runtime never loads code named by a document; it only
 * looks names up here. Keep in sync with catalog/entries.ts (a test checks).
 */
import type { CatalogComponent, ComponentRegistry } from '../runtime/composition.tsx';
import { Solid } from '../elements/basic/solid/Solid.tsx';
import { solidEntry } from '../elements/basic/solid/manifest.ts';
import { Text } from '../elements/basic/text/Text.tsx';
import { textEntry } from '../elements/basic/text/manifest.ts';
import { TitleCard } from '../templates/basic/title-card/TitleCard.tsx';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';
import { entryKey, type CatalogEntry } from '../manifest/types.ts';

function register(pairs: [CatalogEntry, CatalogComponent][]): Record<string, CatalogComponent> {
  const out: Record<string, CatalogComponent> = {};
  for (const [entry, component] of pairs) out[entryKey(entry.id, entry.version)] = component;
  return out;
}

export const components: ComponentRegistry = {
  templates: register([
    [titleCardEntry, TitleCard],
  ]),
  elements: register([
    [solidEntry, Solid],
    [textEntry, Text],
  ]),
};
