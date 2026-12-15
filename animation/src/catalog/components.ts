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
import { captionEntry } from '../elements/text/caption/manifest.ts';
import { selectionBoxEntry } from '../elements/text/selection-box/manifest.ts';
import { chipEntry } from '../elements/label/chip/manifest.ts';
import { leaderLineEntry } from '../elements/label/leader-line/manifest.ts';
import { deviceMockEntry } from '../elements/ui/device-mock/manifest.ts';
import { reactionMascotEntry } from '../elements/ui/reaction-mascot/manifest.ts';
import { specTableEntry } from '../elements/ui/spec-table/manifest.ts';
import { techStageEntry } from '../templates/tech-stage/manifest.ts';
import { Caption } from '../elements/text/caption/Caption.tsx';
import { SelectionBox } from '../elements/text/selection-box/SelectionBox.tsx';
import { Chip } from '../elements/label/chip/Chip.tsx';
import { LeaderLine } from '../elements/label/leader-line/LeaderLine.tsx';
import { DeviceMock } from '../elements/ui/device-mock/DeviceMock.tsx';
import { ReactionMascot } from '../elements/ui/reaction-mascot/ReactionMascot.tsx';
import { SpecTable } from '../elements/ui/spec-table/SpecTable.tsx';
import { TechStage } from '../templates/tech-stage/TechStage.tsx';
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
    [techStageEntry, TechStage],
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
    [captionEntry, Caption],
    [selectionBoxEntry, SelectionBox],
    [chipEntry, Chip],
    [leaderLineEntry, LeaderLine],
    [deviceMockEntry, DeviceMock],
    [reactionMascotEntry, ReactionMascot],
    [specTableEntry, SpecTable],
  ]),
};
