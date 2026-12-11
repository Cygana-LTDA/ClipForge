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
import { GhostIcon } from '../elements/data/ghost-icon/GhostIcon.tsx';
import { ghostIconEntry } from '../elements/data/ghost-icon/manifest.ts';
import { DataLineChart } from '../elements/data/line-chart/DataLineChart.tsx';
import { lineChartEntry } from '../elements/data/line-chart/manifest.ts';
import { NumberTicker } from '../elements/data/number-ticker/NumberTicker.tsx';
import { numberTickerEntry } from '../elements/data/number-ticker/manifest.ts';
import { PaginationDots } from '../elements/data/pagination-dots/PaginationDots.tsx';
import { paginationDotsEntry } from '../elements/data/pagination-dots/manifest.ts';
import { SourceFootnote } from '../elements/label/source-footnote/SourceFootnote.tsx';
import { sourceFootnoteEntry } from '../elements/label/source-footnote/manifest.ts';
import { NumberBadge } from '../elements/text/number-badge/NumberBadge.tsx';
import { numberBadgeEntry } from '../elements/text/number-badge/manifest.ts';
import { Pill } from '../elements/text/pill/Pill.tsx';
import { pillEntry } from '../elements/text/pill/manifest.ts';
import { Grain } from '../elements/texture/grain/Grain.tsx';
import { grainEntry } from '../elements/texture/grain/manifest.ts';
import { TitleCard } from '../templates/basic/title-card/TitleCard.tsx';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';
import { DataSoundMetric } from '../templates/data-sound/metric/DataSoundMetric.tsx';
import { dataSoundMetricEntry } from '../templates/data-sound/metric/manifest.ts';
import { DataSoundSequence } from '../templates/data-sound/sequence/DataSoundSequence.tsx';
import { dataSoundSequenceEntry } from '../templates/data-sound/sequence/manifest.ts';
import { entryKey, type CatalogEntry } from '../manifest/types.ts';

function register(pairs: [CatalogEntry, CatalogComponent][]): Record<string, CatalogComponent> {
  const out: Record<string, CatalogComponent> = {};
  for (const [entry, component] of pairs) out[entryKey(entry.id, entry.version)] = component;
  return out;
}

export const components: ComponentRegistry = {
  templates: register([
    [titleCardEntry, TitleCard],
    [dataSoundMetricEntry, DataSoundMetric],
    [dataSoundSequenceEntry, DataSoundSequence],
  ]),
  elements: register([
    [solidEntry, Solid],
    [textEntry, Text],
    [lineChartEntry, DataLineChart],
    [numberTickerEntry, NumberTicker],
    [paginationDotsEntry, PaginationDots],
    [ghostIconEntry, GhostIcon],
    [pillEntry, Pill],
    [numberBadgeEntry, NumberBadge],
    [sourceFootnoteEntry, SourceFootnote],
    [grainEntry, Grain],
  ]),
};
