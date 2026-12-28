/**
 * Manifest entries of every template and element in the package (no JSX, so
 * the Node build script and tests import this file directly).
 *
 * Adding a template or element: declare its entry in a `manifest.ts` next to
 * the component, list it here AND register the component in
 * `catalog/components.ts`. A test fails if the two lists diverge. `npm run new`
 * does all of it and edits the `scaffold:*` marker lines below: keep them (and
 * the same markers in components.ts and tests/golden/run.ts) where they are.
 */
import type { CatalogEntry } from '../manifest/types.ts';
import { mapRevealEntry, mapRevealEntryV2 } from '../elements/map/reveal/manifest.ts';
import { mapRouteEntry } from '../elements/map/route/manifest.ts';
import { mapFlagFillEntry } from '../elements/map/flag-fill/manifest.ts';
import { spriteSwarmEntry, spriteSwarmEntryV2 } from '../elements/map/sprite-swarm/manifest.ts';
import { scaleCompareEntry } from '../elements/map/scale-compare/manifest.ts';
import { territoryMorphEntry } from '../elements/map/territory-morph/manifest.ts';
import { mapsCompareEntry } from '../templates/maps/compare/manifest.ts';
import { mapsTimelineEntry } from '../templates/maps/timeline/manifest.ts';
import { solidEntry } from '../elements/basic/solid/manifest.ts';
import { textEntry, textEntryV2, textEntryV3 } from '../elements/basic/text/manifest.ts';
import { ghostIconEntry, ghostIconEntryV2 } from '../elements/data/ghost-icon/manifest.ts';
import { lineChartEntry, lineChartEntryV2, lineChartEntryV3 } from '../elements/data/line-chart/manifest.ts';
import { numberTickerEntry } from '../elements/data/number-ticker/manifest.ts';
import { paginationDotsEntry } from '../elements/data/pagination-dots/manifest.ts';
import { sourceFootnoteEntry, sourceFootnoteEntryV2 } from '../elements/label/source-footnote/manifest.ts';
import { numberBadgeEntry, numberBadgeEntryV2 } from '../elements/text/number-badge/manifest.ts';
import { pillEntry } from '../elements/text/pill/manifest.ts';
import { grainEntry } from '../elements/texture/grain/manifest.ts';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';
import { dataSoundMetricEntry, dataSoundMetricEntryV2, dataSoundMetricEntryV3, dataSoundMetricEntryV4 } from '../templates/data-sound/metric/manifest.ts';
import { dataSoundSequenceEntry, dataSoundSequenceEntryV2, dataSoundSequenceEntryV3, dataSoundSequenceEntryV4 } from '../templates/data-sound/sequence/manifest.ts';
import { captionEntry, captionEntryV2, captionEntryV3, captionEntryV4, captionEntryV5, captionEntryV6, captionEntryV7 } from '../elements/text/caption/manifest.ts';
import { selectionBoxEntry, selectionBoxEntryV2 } from '../elements/text/selection-box/manifest.ts';
import { chipEntry, chipEntryV2, chipEntryV3 } from '../elements/label/chip/manifest.ts';
import { leaderLineEntry } from '../elements/label/leader-line/manifest.ts';
import { deviceMockEntry } from '../elements/ui/device-mock/manifest.ts';
import { reactionMascotEntry, reactionMascotEntryV2, reactionMascotEntryV3 } from '../elements/ui/reaction-mascot/manifest.ts';
import { specTableEntry, specTableEntryV2 } from '../elements/ui/spec-table/manifest.ts';
import { techStageEntry, techStageEntryV2, techStageEntryV3, techStageEntryV4 } from '../templates/tech-stage/manifest.ts';
import { arrowEntry } from '../elements/diagram/arrow/manifest.ts';
import { handleWatermarkEntry } from '../elements/label/handle-watermark/manifest.ts';
import { speedBadgeEntry, speedBadgeEntryV2, speedBadgeEntryV3 } from '../elements/label/speed-badge/manifest.ts';
import { imageEntry, imageEntryV2 } from '../elements/media/image/manifest.ts';
import { kenBurnsEntry, kenBurnsEntryV2 } from '../elements/media/ken-burns/manifest.ts';
import { videoEntry } from '../elements/media/video/manifest.ts';
import { titleBandEntry, titleBandEntryV2 } from '../elements/text/title-band/manifest.ts';
import { ctaEndCardEntry, ctaEndCardEntryV2, ctaEndCardEntryV3 } from '../elements/ui/cta-end-card/manifest.ts';
import { curiosityEntry, curiosityEntryV2, curiosityEntryV3, curiosityEntryV4 } from '../templates/curiosity/manifest.ts';
import { keywordPillEntry, keywordPillEntryV2, keywordPillEntryV3, keywordPillEntryV4 } from '../templates/keyword-pill/manifest.ts';
import { countdownEntry, countdownEntryV2, countdownEntryV3 } from '../templates/story/countdown.manifest.ts';
import { hookRevealEntry, hookRevealEntryV2, hookRevealEntryV3, hookRevealEntryV4 } from '../templates/story/hook-reveal.manifest.ts';
import { mythTruthEntry, mythTruthEntryV2, mythTruthEntryV3, mythTruthEntryV4 } from '../templates/story/myth-truth.manifest.ts';
import { rapidFactsEntry, rapidFactsEntryV2, rapidFactsEntryV3 } from '../templates/story/rapid-facts.manifest.ts';

import { devBoardEntry, devBoardEntryV2, devBoardEntryV3, devBoardEntryV4 } from '../templates/dev-board/manifest.ts';
import { bitBoxesEntry } from '../elements/diagram/bit-boxes/manifest.ts';
import { curvedArrowEntry, curvedArrowEntryV2 } from '../elements/diagram/curved-arrow/manifest.ts';
import { flowchartEntry } from '../elements/diagram/flowchart/manifest.ts';
import { handAnnotationEntry } from '../elements/diagram/hand-annotation/manifest.ts';
import { iconDrawEntry, iconDrawEntryV2 } from '../elements/diagram/icon-draw/manifest.ts';
import { lineDrawEntry, lineDrawEntryV2 } from '../elements/diagram/line-draw/manifest.ts';
import { penCursorEntry } from '../elements/diagram/pen-cursor/manifest.ts';
import { tableDrawEntry } from '../elements/diagram/table-draw/manifest.ts';
import { treeEntry, treeEntryV2 } from '../elements/diagram/tree/manifest.ts';
import { typewriterEntry } from '../elements/text/typewriter/manifest.ts';
import { menuCursorEntry, menuCursorEntryV2 } from '../elements/ui/menu-cursor/manifest.ts';
import { terminalEntry, terminalEntryV2 } from '../elements/ui/terminal/manifest.ts';
import { handoffEntry, handoffEntryV2, handoffEntryV3, handoffEntryV4 } from '../templates/flow/handoff/manifest.ts';
import { formulaBlockEntry, formulaBlockEntryV2 } from '../elements/text/formula-block/manifest.ts';
import { blockEntry, blockEntryV2 } from '../elements/basic/block/manifest.ts';
import { brandGroundEntry } from '../elements/texture/brand-ground/manifest.ts';
import { signOffEntry } from '../elements/brand/sign-off/manifest.ts';
import { lottieEntry } from '../elements/media/lottie/manifest.ts';
import { wordRotateEntry } from '../elements/text/word-rotate/manifest.ts';
import { kineticWordStackEntry, kineticWordStackEntryV2 } from '../elements/text/kinetic-word-stack/manifest.ts';
import { charScrambleEntry } from '../elements/text/char-scramble/manifest.ts';
import { perLetterScatterEntry } from '../elements/text/per-letter-scatter/manifest.ts';
import { markerHighlightEntry, markerHighlightEntryV2 } from '../elements/text/marker-highlight/manifest.ts';
import { sceneTitleEntry, sceneTitleEntryV2, sceneTitleEntryV3 } from '../elements/text/scene-title/manifest.ts';
import { clipWipeEntry } from '../elements/motion/clip-wipe/manifest.ts';
import { moveEntry, moveEntryV2, moveEntryV3 } from '../elements/motion/move/manifest.ts';
import { followArrowEntry } from '../elements/diagram/follow-arrow/manifest.ts';
import { progressBarEntry } from '../elements/ui/progress-bar/manifest.ts';
import { patternEntry } from '../elements/motion/pattern/manifest.ts';
import { pathEntry } from '../elements/motion/path/manifest.ts';
import { zoomPulseEntry } from '../elements/motion/zoom-pulse/manifest.ts';
import { windowFrameEntry } from '../elements/ui/window-frame/manifest.ts';
import { splitScreenEntry } from '../elements/layout/split-screen/manifest.ts';
import { counterMetricEntry } from '../elements/data/counter-metric/manifest.ts';
import { statCardEntry } from '../elements/data/stat-card/manifest.ts';
import { progressRingEntry } from '../elements/data/progress-ring/manifest.ts';
import { barRevealEntry, barRevealEntryV2 } from '../elements/data/bar-reveal/manifest.ts';
import { timelineScrollEntry, timelineScrollEntryV2 } from '../elements/data/timeline-scroll/manifest.ts';
import { acronymRevealEntry } from '../elements/text/acronym-reveal/manifest.ts';
import { titlePopEntry } from '../elements/text/title-pop/manifest.ts';
import { repairBenchEntry, repairBenchEntryV2, repairBenchEntryV3 } from '../elements/scene/repair-bench/manifest.ts';
import { lightStudioEntry, lightStudioEntryV2, lightStudioEntryV3 } from '../elements/scene/light-studio/manifest.ts';
import { meetingTableEntry, meetingTableEntryV2 } from '../elements/scene/meeting-table/manifest.ts';
import { labRoomEntry, labRoomEntryV2, receptionRoomEntry, receptionRoomEntryV2, receptionRoomEntryV3, serverRoomEntry, serverRoomEntryV2, serverRoomEntryV3, serverRoomEntryV4, supportRoomEntry, supportRoomEntryV2, teamRoomEntry, teamRoomEntryV2 } from '../elements/scene/rooms/entry.ts';
import { particlesEntry } from '../elements/texture/particles/manifest.ts';
import { supportDeskEntry, supportDeskEntryV2, supportDeskEntryV3, supportDeskEntryV4 } from '../elements/scene/support-desk/manifest.ts';
import { clientEntry, clientEntryV2, clientEntryV3 } from '../elements/character/client/manifest.ts';
import { networkRoomEntry } from '../elements/scene/network-room/manifest.ts';
import { receptionCounterEntry } from '../elements/scene/reception-counter/manifest.ts';
// scaffold:imports

export const templateEntries: readonly CatalogEntry[] = [
  titleCardEntry,
  dataSoundMetricEntry,
  dataSoundSequenceEntry,
  dataSoundMetricEntryV2,
  dataSoundMetricEntryV3,
  dataSoundMetricEntryV4,
  dataSoundSequenceEntryV2,
  dataSoundSequenceEntryV3,
  dataSoundSequenceEntryV4,
  techStageEntry,
  techStageEntryV2,
  techStageEntryV3,
  techStageEntryV4,
  keywordPillEntry,
  keywordPillEntryV2,
  keywordPillEntryV3,
  keywordPillEntryV4,
  curiosityEntry,
  curiosityEntryV2,
  curiosityEntryV3,
  curiosityEntryV4,
  hookRevealEntry,
  hookRevealEntryV2,
  hookRevealEntryV3,
  hookRevealEntryV4,
  countdownEntry,
  countdownEntryV2,
  countdownEntryV3,
  mythTruthEntry,
  mythTruthEntryV2,
  mythTruthEntryV3,
  mythTruthEntryV4,
  rapidFactsEntry,
  rapidFactsEntryV2,
  rapidFactsEntryV3,
  mapsCompareEntry,
  mapsTimelineEntry,
  devBoardEntry,
  devBoardEntryV2,
  devBoardEntryV3,
  devBoardEntryV4,
  handoffEntry,
  handoffEntryV2,
  handoffEntryV3,
  handoffEntryV4,
  // scaffold:templates
];

export const elementEntries: readonly CatalogEntry[] = [
  solidEntry,
  textEntry,
  textEntryV2,
  textEntryV3,
  lineChartEntry,
  lineChartEntryV2,
  lineChartEntryV3,
  numberTickerEntry,
  paginationDotsEntry,
  ghostIconEntry,
  ghostIconEntryV2,
  pillEntry,
  numberBadgeEntry,
  numberBadgeEntryV2,
  sourceFootnoteEntry,
  sourceFootnoteEntryV2,
  grainEntry,
  captionEntry,
  captionEntryV2,
  captionEntryV3,
  captionEntryV4,
  captionEntryV5,
  captionEntryV6,
  captionEntryV7,
  selectionBoxEntry,
  selectionBoxEntryV2,
  chipEntry,
  chipEntryV2,
  chipEntryV3,
  leaderLineEntry,
  deviceMockEntry,
  reactionMascotEntry,
  reactionMascotEntryV2,
  reactionMascotEntryV3,
  specTableEntry,
  specTableEntryV2,
  // F5 media, text and composition elements.
  imageEntry,
  imageEntryV2,
  kenBurnsEntry,
  kenBurnsEntryV2,
  videoEntry,
  titleBandEntry,
  titleBandEntryV2,
  speedBadgeEntry,
  speedBadgeEntryV2,
  speedBadgeEntryV3,
  ctaEndCardEntry,
  ctaEndCardEntryV2,
  ctaEndCardEntryV3,
  handleWatermarkEntry,
  arrowEntry,
  // F5 maps.
  mapRevealEntry,
  mapRevealEntryV2,
  mapRouteEntry,
  mapFlagFillEntry,
  spriteSwarmEntry,
  spriteSwarmEntryV2,
  scaleCompareEntry,
  territoryMorphEntry,
  // F5 dev board (Lousa dev): diagram, typewriter, terminal and menu elements.
  lineDrawEntry,
  lineDrawEntryV2,
  iconDrawEntry,
  iconDrawEntryV2,
  curvedArrowEntry,
  curvedArrowEntryV2,
  treeEntry,
  treeEntryV2,
  flowchartEntry,
  tableDrawEntry,
  bitBoxesEntry,
  handAnnotationEntry,
  penCursorEntry,
  typewriterEntry,
  terminalEntry,
  terminalEntryV2,
  menuCursorEntry,
  menuCursorEntryV2,
  formulaBlockEntry,
  formulaBlockEntryV2,
  blockEntry,
  blockEntryV2,
  brandGroundEntry,
  signOffEntry,
  lottieEntry,
  wordRotateEntry,
  kineticWordStackEntry,
  kineticWordStackEntryV2,
  charScrambleEntry,
  perLetterScatterEntry,
  markerHighlightEntry,
  markerHighlightEntryV2,
  sceneTitleEntry,
  sceneTitleEntryV2,
  sceneTitleEntryV3,
  clipWipeEntry,
  zoomPulseEntry,
  windowFrameEntry,
  splitScreenEntry,
  counterMetricEntry,
  statCardEntry,
  progressRingEntry,
  barRevealEntry,
  barRevealEntryV2,
  timelineScrollEntry,
  timelineScrollEntryV2,
  acronymRevealEntry,
  titlePopEntry,
  repairBenchEntry,
  repairBenchEntryV2,
  repairBenchEntryV3,
  lightStudioEntry,
  lightStudioEntryV2,
  lightStudioEntryV3,
  meetingTableEntry,
  meetingTableEntryV2,
  teamRoomEntry,
  teamRoomEntryV2,
  supportRoomEntry,
  supportRoomEntryV2,
  serverRoomEntry,
  serverRoomEntryV2,
  serverRoomEntryV3,
  serverRoomEntryV4,
  labRoomEntry,
  labRoomEntryV2,
  receptionRoomEntry,
  receptionRoomEntryV2,
  receptionRoomEntryV3,
  particlesEntry,
  supportDeskEntry,
  supportDeskEntryV2,
  supportDeskEntryV3,
  supportDeskEntryV4,
  clientEntry,
  clientEntryV2,
  clientEntryV3,
  networkRoomEntry,
  receptionCounterEntry,
  moveEntry,
  moveEntryV2,
  moveEntryV3,
  pathEntry,
  followArrowEntry,
  progressBarEntry,
  patternEntry,
  // scaffold:elements
];
