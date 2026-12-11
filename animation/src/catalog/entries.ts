/**
 * Manifest entries of every template and element in the package (no JSX, so
 * the Node build script and tests import this file directly).
 *
 * Adding a template or element: declare its entry in a `manifest.ts` next to
 * the component, list it here AND register the component in
 * `catalog/components.ts`. A test fails if the two lists diverge.
 */
import type { CatalogEntry } from '../manifest/types.ts';
import { solidEntry } from '../elements/basic/solid/manifest.ts';
import { textEntry } from '../elements/basic/text/manifest.ts';
import { ghostIconEntry } from '../elements/data/ghost-icon/manifest.ts';
import { lineChartEntry } from '../elements/data/line-chart/manifest.ts';
import { numberTickerEntry } from '../elements/data/number-ticker/manifest.ts';
import { paginationDotsEntry } from '../elements/data/pagination-dots/manifest.ts';
import { sourceFootnoteEntry } from '../elements/label/source-footnote/manifest.ts';
import { numberBadgeEntry } from '../elements/text/number-badge/manifest.ts';
import { pillEntry } from '../elements/text/pill/manifest.ts';
import { grainEntry } from '../elements/texture/grain/manifest.ts';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';
import { dataSoundMetricEntry } from '../templates/data-sound/metric/manifest.ts';
import { dataSoundSequenceEntry } from '../templates/data-sound/sequence/manifest.ts';
import { captionEntry } from '../elements/text/caption/manifest.ts';
import { selectionBoxEntry } from '../elements/text/selection-box/manifest.ts';
import { chipEntry } from '../elements/label/chip/manifest.ts';
import { leaderLineEntry } from '../elements/label/leader-line/manifest.ts';
import { deviceMockEntry } from '../elements/ui/device-mock/manifest.ts';
import { reactionMascotEntry } from '../elements/ui/reaction-mascot/manifest.ts';
import { specTableEntry } from '../elements/ui/spec-table/manifest.ts';
import { techStageEntry } from '../templates/tech-stage/manifest.ts';

export const templateEntries: readonly CatalogEntry[] = [titleCardEntry, dataSoundMetricEntry, dataSoundSequenceEntry, techStageEntry];

export const elementEntries: readonly CatalogEntry[] = [
  solidEntry,
  textEntry,
  lineChartEntry,
  numberTickerEntry,
  paginationDotsEntry,
  ghostIconEntry,
  pillEntry,
  numberBadgeEntry,
  sourceFootnoteEntry,
  grainEntry,
  captionEntry,
  selectionBoxEntry,
  chipEntry,
  leaderLineEntry,
  deviceMockEntry,
  reactionMascotEntry,
  specTableEntry,
];
