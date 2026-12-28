/**
 * Component registry: maps `${id}@${version}` to the React component compiled
 * into the bundle. The runtime never loads code named by a document; it only
 * looks names up here. Keep in sync with catalog/entries.ts (a test checks).
 * `npm run new` edits the `scaffold:*` marker lines: keep them where they are.
 */
import type { CatalogComponent, ComponentRegistry } from '../runtime/composition.tsx';
import { Solid } from '../elements/basic/solid/Solid.tsx';
import { solidEntry } from '../elements/basic/solid/manifest.ts';
import { Text, TextV3 } from '../elements/basic/text/Text.tsx';
import { textEntry, textEntryV2, textEntryV3 } from '../elements/basic/text/manifest.ts';
import { GhostIcon } from '../elements/data/ghost-icon/GhostIcon.tsx';
import { ghostIconEntry, ghostIconEntryV2 } from '../elements/data/ghost-icon/manifest.ts';
import { DataLineChart, DataLineChartV2, DataLineChartV3 } from '../elements/data/line-chart/DataLineChart.tsx';
import { lineChartEntry, lineChartEntryV2, lineChartEntryV3 } from '../elements/data/line-chart/manifest.ts';
import { NumberTicker } from '../elements/data/number-ticker/NumberTicker.tsx';
import { numberTickerEntry } from '../elements/data/number-ticker/manifest.ts';
import { PaginationDots } from '../elements/data/pagination-dots/PaginationDots.tsx';
import { paginationDotsEntry } from '../elements/data/pagination-dots/manifest.ts';
import { SourceFootnote } from '../elements/label/source-footnote/SourceFootnote.tsx';
import { sourceFootnoteEntry, sourceFootnoteEntryV2 } from '../elements/label/source-footnote/manifest.ts';
import { NumberBadge } from '../elements/text/number-badge/NumberBadge.tsx';
import { numberBadgeEntry, numberBadgeEntryV2 } from '../elements/text/number-badge/manifest.ts';
import { Pill } from '../elements/text/pill/Pill.tsx';
import { pillEntry } from '../elements/text/pill/manifest.ts';
import { Grain } from '../elements/texture/grain/Grain.tsx';
import { grainEntry } from '../elements/texture/grain/manifest.ts';
import { TitleCard } from '../templates/basic/title-card/TitleCard.tsx';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';
import { DataSoundMetric, DataSoundMetricV2, DataSoundMetricV3, DataSoundMetricV4 } from '../templates/data-sound/metric/DataSoundMetric.tsx';
import { dataSoundMetricEntry, dataSoundMetricEntryV2, dataSoundMetricEntryV3, dataSoundMetricEntryV4 } from '../templates/data-sound/metric/manifest.ts';
import { DataSoundSequence, DataSoundSequenceV2, DataSoundSequenceV3, DataSoundSequenceV4 } from '../templates/data-sound/sequence/DataSoundSequence.tsx';
import { dataSoundSequenceEntry, dataSoundSequenceEntryV2, dataSoundSequenceEntryV3, dataSoundSequenceEntryV4 } from '../templates/data-sound/sequence/manifest.ts';
import { captionEntry, captionEntryV2, captionEntryV3, captionEntryV4, captionEntryV5, captionEntryV6, captionEntryV7 } from '../elements/text/caption/manifest.ts';
import { selectionBoxEntry, selectionBoxEntryV2 } from '../elements/text/selection-box/manifest.ts';
import { chipEntry, chipEntryV2, chipEntryV3 } from '../elements/label/chip/manifest.ts';
import { leaderLineEntry } from '../elements/label/leader-line/manifest.ts';
import { deviceMockEntry } from '../elements/ui/device-mock/manifest.ts';
import { reactionMascotEntry, reactionMascotEntryV2, reactionMascotEntryV3 } from '../elements/ui/reaction-mascot/manifest.ts';
import { specTableEntry, specTableEntryV2 } from '../elements/ui/spec-table/manifest.ts';
import { techStageEntry, techStageEntryV2, techStageEntryV3, techStageEntryV4 } from '../templates/tech-stage/manifest.ts';
import { Caption, CaptionV2, CaptionV3, CaptionV5, CaptionV7 } from '../elements/text/caption/Caption.tsx';
import { SelectionBox, SelectionBoxV2 } from '../elements/text/selection-box/SelectionBox.tsx';
import { Chip, ChipV2 } from '../elements/label/chip/Chip.tsx';
import { LeaderLine } from '../elements/label/leader-line/LeaderLine.tsx';
import { DeviceMock } from '../elements/ui/device-mock/DeviceMock.tsx';
import { ReactionMascot, ReactionMascotV3 } from '../elements/ui/reaction-mascot/ReactionMascot.tsx';
import { SpecTable } from '../elements/ui/spec-table/SpecTable.tsx';
import { TechStage, TechStageV2, TechStageV3, TechStageV4 } from '../templates/tech-stage/TechStage.tsx';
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
import { Arrow } from '../elements/diagram/arrow/Arrow.tsx';
import { HandleWatermark } from '../elements/label/handle-watermark/HandleWatermark.tsx';
import { SpeedBadge } from '../elements/label/speed-badge/SpeedBadge.tsx';
import { ImageLayer } from '../elements/media/image/ImageLayer.tsx';
import { KenBurns, KenBurnsV2 } from '../elements/media/ken-burns/KenBurns.tsx';
import { VideoLayer } from '../elements/media/video/VideoLayer.tsx';
import { TitleBand } from '../elements/text/title-band/TitleBand.tsx';
import { CtaEndCard } from '../elements/ui/cta-end-card/CtaEndCard.tsx';
import { Curiosity, CuriosityV2, CuriosityV3 } from '../templates/curiosity/Curiosity.tsx';
import { KeywordPill, KeywordPillV2, KeywordPillV3, KeywordPillV4 } from '../templates/keyword-pill/KeywordPill.tsx';
import { Countdown, CountdownV2, CountdownV3 } from '../templates/story/Countdown.tsx';
import { HookReveal, HookRevealV2, HookRevealV3, HookRevealV4 } from '../templates/story/HookReveal.tsx';
import { MythTruth, MythTruthV2, MythTruthV3, MythTruthV4 } from '../templates/story/MythTruth.tsx';
import { RapidFacts, RapidFactsV2, RapidFactsV3 } from '../templates/story/RapidFacts.tsx';
import { entryKey, type CatalogEntry } from '../manifest/types.ts';
import { mapRevealEntry, mapRevealEntryV2 } from '../elements/map/reveal/manifest.ts';
import { mapRouteEntry } from '../elements/map/route/manifest.ts';
import { MapRoute } from '../elements/map/route/MapRoute.tsx';
import { MapReveal } from '../elements/map/reveal/MapReveal.tsx';
import { mapFlagFillEntry } from '../elements/map/flag-fill/manifest.ts';
import { FlagFill } from '../elements/map/flag-fill/FlagFill.tsx';
import { spriteSwarmEntry, spriteSwarmEntryV2 } from '../elements/map/sprite-swarm/manifest.ts';
import { SpriteSwarm, SpriteSwarmV2 } from '../elements/map/sprite-swarm/SpriteSwarm.tsx';
import { scaleCompareEntry } from '../elements/map/scale-compare/manifest.ts';
import { ScaleCompare } from '../elements/map/scale-compare/ScaleCompare.tsx';
import { territoryMorphEntry } from '../elements/map/territory-morph/manifest.ts';
import { TerritoryMorph } from '../elements/map/territory-morph/TerritoryMorph.tsx';
import { mapsCompareEntry } from '../templates/maps/compare/manifest.ts';
import { MapsCompare } from '../templates/maps/compare/MapsCompare.tsx';
import { mapsTimelineEntry } from '../templates/maps/timeline/manifest.ts';
import { MapsTimeline } from '../templates/maps/timeline/MapsTimeline.tsx';

import { devBoardEntry, devBoardEntryV2, devBoardEntryV3, devBoardEntryV4 } from '../templates/dev-board/manifest.ts';
import { DevBoard, DevBoardV2, DevBoardV3, DevBoardV4 } from '../templates/dev-board/DevBoard.tsx';
import { bitBoxesEntry } from '../elements/diagram/bit-boxes/manifest.ts';
import { BitBoxes } from '../elements/diagram/bit-boxes/BitBoxes.tsx';
import { curvedArrowEntry, curvedArrowEntryV2 } from '../elements/diagram/curved-arrow/manifest.ts';
import { CurvedArrow, CurvedArrowV2 } from '../elements/diagram/curved-arrow/CurvedArrow.tsx';
import { flowchartEntry } from '../elements/diagram/flowchart/manifest.ts';
import { Flowchart } from '../elements/diagram/flowchart/Flowchart.tsx';
import { handAnnotationEntry } from '../elements/diagram/hand-annotation/manifest.ts';
import { HandAnnotation } from '../elements/diagram/hand-annotation/HandAnnotation.tsx';
import { iconDrawEntry, iconDrawEntryV2 } from '../elements/diagram/icon-draw/manifest.ts';
import { IconDraw, IconDrawV2 } from '../elements/diagram/icon-draw/IconDraw.tsx';
import { lineDrawEntry, lineDrawEntryV2 } from '../elements/diagram/line-draw/manifest.ts';
import { LineDraw, LineDrawV2 } from '../elements/diagram/line-draw/LineDraw.tsx';
import { penCursorEntry } from '../elements/diagram/pen-cursor/manifest.ts';
import { PenCursor } from '../elements/diagram/pen-cursor/PenCursor.tsx';
import { tableDrawEntry } from '../elements/diagram/table-draw/manifest.ts';
import { TableDraw } from '../elements/diagram/table-draw/TableDraw.tsx';
import { treeEntry, treeEntryV2 } from '../elements/diagram/tree/manifest.ts';
import { Tree, TreeV2 } from '../elements/diagram/tree/Tree.tsx';
import { typewriterEntry } from '../elements/text/typewriter/manifest.ts';
import { Typewriter } from '../elements/text/typewriter/Typewriter.tsx';
import { menuCursorEntry, menuCursorEntryV2 } from '../elements/ui/menu-cursor/manifest.ts';
import { MenuCursor, MenuCursorV2 } from '../elements/ui/menu-cursor/MenuCursor.tsx';
import { terminalEntry, terminalEntryV2 } from '../elements/ui/terminal/manifest.ts';
import { Terminal, TerminalV2 } from '../elements/ui/terminal/Terminal.tsx';
import { handoffEntry, handoffEntryV2, handoffEntryV3, handoffEntryV4 } from '../templates/flow/handoff/manifest.ts';
import { Handoff, HandoffV2, HandoffV3, HandoffV4 } from '../templates/flow/handoff/Handoff.tsx';
import { formulaBlockEntry, formulaBlockEntryV2 } from '../elements/text/formula-block/manifest.ts';
import { FormulaBlock, FormulaBlockV2 } from '../elements/text/formula-block/FormulaBlock.tsx';
import { blockEntry, blockEntryV2 } from '../elements/basic/block/manifest.ts';
import { Block, BlockV2 } from '../elements/basic/block/Block.tsx';
import { brandGroundEntry } from '../elements/texture/brand-ground/manifest.ts';
import { BrandGround } from '../elements/texture/brand-ground/BrandGround.tsx';
import { signOffEntry } from '../elements/brand/sign-off/manifest.ts';
import { SignOff } from '../elements/brand/sign-off/SignOff.tsx';
import { lottieEntry } from '../elements/media/lottie/manifest.ts';
import { LottieLayer } from '../elements/media/lottie/LottieLayer.tsx';
import { wordRotateEntry } from '../elements/text/word-rotate/manifest.ts';
import { WordRotate } from '../elements/text/word-rotate/WordRotate.tsx';
import { kineticWordStackEntry, kineticWordStackEntryV2 } from '../elements/text/kinetic-word-stack/manifest.ts';
import { KineticWordStack, KineticWordStackV2 } from '../elements/text/kinetic-word-stack/KineticWordStack.tsx';
import { charScrambleEntry } from '../elements/text/char-scramble/manifest.ts';
import { CharScramble } from '../elements/text/char-scramble/CharScramble.tsx';
import { perLetterScatterEntry } from '../elements/text/per-letter-scatter/manifest.ts';
import { PerLetterScatter } from '../elements/text/per-letter-scatter/PerLetterScatter.tsx';
import { markerHighlightEntry, markerHighlightEntryV2 } from '../elements/text/marker-highlight/manifest.ts';
import { MarkerHighlight, MarkerHighlightV2 } from '../elements/text/marker-highlight/MarkerHighlight.tsx';
import { sceneTitleEntry, sceneTitleEntryV2, sceneTitleEntryV3 } from '../elements/text/scene-title/manifest.ts';
import { SceneTitle } from '../elements/text/scene-title/SceneTitle.tsx';
import { clipWipeEntry } from '../elements/motion/clip-wipe/manifest.ts';
import { ClipWipe } from '../elements/motion/clip-wipe/ClipWipe.tsx';
import { moveEntry, moveEntryV2, moveEntryV3 } from '../elements/motion/move/manifest.ts';
import { Move } from '../elements/motion/move/Move.tsx';
import { followArrowEntry } from '../elements/diagram/follow-arrow/manifest.ts';
import { FollowArrow } from '../elements/diagram/follow-arrow/FollowArrow.tsx';
import { progressBarEntry } from '../elements/ui/progress-bar/manifest.ts';
import { patternEntry } from '../elements/motion/pattern/manifest.ts';
import { ProgressBar } from '../elements/ui/progress-bar/ProgressBar.tsx';
import { Pattern } from '../elements/motion/pattern/Pattern.tsx';
import { pathEntry } from '../elements/motion/path/manifest.ts';
import { PathWalk } from '../elements/motion/path/PathWalk.tsx';
import { zoomPulseEntry } from '../elements/motion/zoom-pulse/manifest.ts';
import { ZoomPulse } from '../elements/motion/zoom-pulse/ZoomPulse.tsx';
import { windowFrameEntry } from '../elements/ui/window-frame/manifest.ts';
import { WindowFrame } from '../elements/ui/window-frame/WindowFrame.tsx';
import { splitScreenEntry } from '../elements/layout/split-screen/manifest.ts';
import { SplitScreen } from '../elements/layout/split-screen/SplitScreen.tsx';
import { counterMetricEntry } from '../elements/data/counter-metric/manifest.ts';
import { CounterMetric } from '../elements/data/counter-metric/CounterMetric.tsx';
import { statCardEntry } from '../elements/data/stat-card/manifest.ts';
import { StatCard } from '../elements/data/stat-card/StatCard.tsx';
import { progressRingEntry } from '../elements/data/progress-ring/manifest.ts';
import { ProgressRing } from '../elements/data/progress-ring/ProgressRing.tsx';
import { barRevealEntry, barRevealEntryV2 } from '../elements/data/bar-reveal/manifest.ts';
import { BarReveal } from '../elements/data/bar-reveal/BarReveal.tsx';
import { timelineScrollEntry, timelineScrollEntryV2 } from '../elements/data/timeline-scroll/manifest.ts';
import { TimelineScroll } from '../elements/data/timeline-scroll/TimelineScroll.tsx';
import { acronymRevealEntry } from '../elements/text/acronym-reveal/manifest.ts';
import { AcronymReveal } from '../elements/text/acronym-reveal/AcronymReveal.tsx';
import { titlePopEntry } from '../elements/text/title-pop/manifest.ts';
import { TitlePop } from '../elements/text/title-pop/TitlePop.tsx';
import { repairBenchEntry, repairBenchEntryV2, repairBenchEntryV3 } from '../elements/scene/repair-bench/manifest.ts';
import { RepairBench } from '../elements/scene/repair-bench/RepairBench.tsx';
import { lightStudioEntry, lightStudioEntryV2, lightStudioEntryV3 } from '../elements/scene/light-studio/manifest.ts';
import { LightStudio, LightStudioV3 } from '../elements/scene/light-studio/LightStudio.tsx';
import { meetingTableEntry, meetingTableEntryV2 } from '../elements/scene/meeting-table/manifest.ts';
import { MeetingTable } from '../elements/scene/meeting-table/MeetingTable.tsx';
import { labRoomEntry, labRoomEntryV2, receptionRoomEntry, receptionRoomEntryV2, receptionRoomEntryV3, serverRoomEntry, serverRoomEntryV2, serverRoomEntryV3, serverRoomEntryV4, supportRoomEntry, supportRoomEntryV2, teamRoomEntry, teamRoomEntryV2 } from '../elements/scene/rooms/entry.ts';
import { LabRoom, LabRoomV2, ReceptionRoom, ReceptionRoomV2, ReceptionRoomV3, ServerRoom, ServerRoomV2, ServerRoomV3, ServerRoomV4, SupportRoom, SupportRoomV2, TeamRoom, TeamRoomV2 } from '../elements/scene/rooms/scenes.ts';
import { particlesEntry } from '../elements/texture/particles/manifest.ts';
import { Particles } from '../elements/texture/particles/Particles.tsx';
import { supportDeskEntry, supportDeskEntryV2, supportDeskEntryV3, supportDeskEntryV4 } from '../elements/scene/support-desk/manifest.ts';
import { SupportDesk, SupportDeskV3, SupportDeskV4 } from '../elements/scene/support-desk/SupportDesk.tsx';
import { clientEntry, clientEntryV2, clientEntryV3 } from '../elements/character/client/manifest.ts';
import { Client } from '../elements/character/client/Client.tsx';
import { networkRoomEntry } from '../elements/scene/network-room/manifest.ts';
import { NetworkRoom } from '../elements/scene/network-room/NetworkRoom.tsx';
import { receptionCounterEntry } from '../elements/scene/reception-counter/manifest.ts';
import { ReceptionCounter } from '../elements/scene/reception-counter/ReceptionCounter.tsx';
// scaffold:imports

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
    [dataSoundMetricEntryV2, DataSoundMetricV2],
    [dataSoundMetricEntryV3, DataSoundMetricV3],
    [dataSoundMetricEntryV4, DataSoundMetricV4],
    [dataSoundSequenceEntryV2, DataSoundSequenceV2],
    [dataSoundSequenceEntryV3, DataSoundSequenceV3],
    [dataSoundSequenceEntryV4, DataSoundSequenceV4],
    [techStageEntry, TechStage],
    [techStageEntryV2, TechStageV2],
    [techStageEntryV3, TechStageV3],
    [techStageEntryV4, TechStageV4],
    [keywordPillEntry, KeywordPill],
    [keywordPillEntryV2, KeywordPillV2],
    [keywordPillEntryV3, KeywordPillV3],
    [keywordPillEntryV4, KeywordPillV4],
    [curiosityEntry, Curiosity],
    [curiosityEntryV2, CuriosityV2],
    [curiosityEntryV3, CuriosityV3],
    [curiosityEntryV4, CuriosityV3],
    [hookRevealEntry, HookReveal],
    [hookRevealEntryV2, HookRevealV2],
    [hookRevealEntryV3, HookRevealV3],
    [hookRevealEntryV4, HookRevealV4],
    [countdownEntry, Countdown],
    [countdownEntryV2, CountdownV2],
    [countdownEntryV3, CountdownV3],
    [mythTruthEntry, MythTruth],
    [mythTruthEntryV2, MythTruthV2],
    [mythTruthEntryV3, MythTruthV3],
    [mythTruthEntryV4, MythTruthV4],
    [rapidFactsEntry, RapidFacts],
    [rapidFactsEntryV2, RapidFactsV2],
    [rapidFactsEntryV3, RapidFactsV3],
    // F5 maps.
    [mapsCompareEntry, MapsCompare],
    [mapsTimelineEntry, MapsTimeline],
    // F5 dev board (Lousa dev).
    [devBoardEntry, DevBoard],
    [devBoardEntryV2, DevBoardV2],
    [devBoardEntryV3, DevBoardV3],
    [devBoardEntryV4, DevBoardV4],
    [handoffEntry, Handoff],
    [handoffEntryV2, HandoffV2],
    [handoffEntryV3, HandoffV3],
    [handoffEntryV4, HandoffV4],
    // scaffold:templates
  ]),
  elements: register([
    [solidEntry, Solid],
    [textEntry, Text],
    [textEntryV2, Text],
    [textEntryV3, TextV3],
    [lineChartEntry, DataLineChart],
    [lineChartEntryV2, DataLineChartV2],
    [lineChartEntryV3, DataLineChartV3],
    [numberTickerEntry, NumberTicker],
    [paginationDotsEntry, PaginationDots],
    [ghostIconEntry, GhostIcon],
    [ghostIconEntryV2, GhostIcon],
    [pillEntry, Pill],
    [numberBadgeEntry, NumberBadge],
    [numberBadgeEntryV2, NumberBadge],
    [sourceFootnoteEntry, SourceFootnote],
    [sourceFootnoteEntryV2, SourceFootnote],
    [grainEntry, Grain],
    [captionEntry, Caption],
    [captionEntryV2, CaptionV2],
    [captionEntryV3, CaptionV3],
    [captionEntryV4, CaptionV3],
    [captionEntryV5, CaptionV5],
    [captionEntryV6, CaptionV5],
    [captionEntryV7, CaptionV7],
    [selectionBoxEntry, SelectionBox],
    [selectionBoxEntryV2, SelectionBoxV2],
    [chipEntry, Chip],
    [chipEntryV2, ChipV2],
    [chipEntryV3, ChipV2],
    [leaderLineEntry, LeaderLine],
    [deviceMockEntry, DeviceMock],
    [reactionMascotEntry, ReactionMascot],
    [reactionMascotEntryV2, ReactionMascot],
    [reactionMascotEntryV3, ReactionMascotV3],
    [specTableEntry, SpecTable],
    [specTableEntryV2, SpecTable],
    // F5 media, text and composition elements.
    [imageEntry, ImageLayer],
    [imageEntryV2, ImageLayer],
    [kenBurnsEntry, KenBurns],
    [kenBurnsEntryV2, KenBurnsV2],
    [videoEntry, VideoLayer],
    [titleBandEntry, TitleBand],
    [titleBandEntryV2, TitleBand],
    [speedBadgeEntry, SpeedBadge],
    [speedBadgeEntryV2, SpeedBadge],
    [speedBadgeEntryV3, SpeedBadge],
    [ctaEndCardEntry, CtaEndCard],
    [ctaEndCardEntryV2, CtaEndCard],
    [ctaEndCardEntryV3, CtaEndCard],
    [handleWatermarkEntry, HandleWatermark],
    [arrowEntry, Arrow],
    // F5 maps.
    [mapRevealEntry, MapReveal],
    [mapRevealEntryV2, MapReveal],
    [mapRouteEntry, MapRoute],
    [mapFlagFillEntry, FlagFill],
    [spriteSwarmEntry, SpriteSwarm],
    [spriteSwarmEntryV2, SpriteSwarmV2],
    [scaleCompareEntry, ScaleCompare],
    [territoryMorphEntry, TerritoryMorph],
    // F5 dev board: diagram, typewriter, terminal and menu elements.
    [lineDrawEntry, LineDraw],
    [lineDrawEntryV2, LineDrawV2],
    [iconDrawEntry, IconDraw],
    [iconDrawEntryV2, IconDrawV2],
    [curvedArrowEntry, CurvedArrow],
    [curvedArrowEntryV2, CurvedArrowV2],
    [treeEntry, Tree],
    [treeEntryV2, TreeV2],
    [flowchartEntry, Flowchart],
    [tableDrawEntry, TableDraw],
    [bitBoxesEntry, BitBoxes],
    [handAnnotationEntry, HandAnnotation],
    [penCursorEntry, PenCursor],
    [typewriterEntry, Typewriter],
    [terminalEntry, Terminal],
    [terminalEntryV2, TerminalV2],
    [menuCursorEntry, MenuCursor],
    [menuCursorEntryV2, MenuCursorV2],
    [formulaBlockEntry, FormulaBlock],
    [formulaBlockEntryV2, FormulaBlockV2],
    [blockEntry, Block],
    [blockEntryV2, BlockV2],
    [brandGroundEntry, BrandGround],
    [signOffEntry, SignOff],
    [lottieEntry, LottieLayer],
    [wordRotateEntry, WordRotate],
    [kineticWordStackEntry, KineticWordStack],
    [kineticWordStackEntryV2, KineticWordStackV2],
    [charScrambleEntry, CharScramble],
    [perLetterScatterEntry, PerLetterScatter],
    [markerHighlightEntry, MarkerHighlight],
    [markerHighlightEntryV2, MarkerHighlightV2],
    [sceneTitleEntry, SceneTitle],
    [sceneTitleEntryV2, SceneTitle],
    [sceneTitleEntryV3, SceneTitle],
    [clipWipeEntry, ClipWipe],
    [zoomPulseEntry, ZoomPulse],
    [windowFrameEntry, WindowFrame],
    [splitScreenEntry, SplitScreen],
    [counterMetricEntry, CounterMetric],
    [statCardEntry, StatCard],
    [progressRingEntry, ProgressRing],
    [barRevealEntry, BarReveal],
    [barRevealEntryV2, BarReveal],
    [timelineScrollEntry, TimelineScroll],
    [timelineScrollEntryV2, TimelineScroll],
    [acronymRevealEntry, AcronymReveal],
    [titlePopEntry, TitlePop],
    [repairBenchEntry, RepairBench],
    [repairBenchEntryV2, RepairBench],
    [repairBenchEntryV3, RepairBench],
    [lightStudioEntry, LightStudio],
    [lightStudioEntryV2, LightStudio],
    [lightStudioEntryV3, LightStudioV3],
    [meetingTableEntry, MeetingTable],
    [meetingTableEntryV2, MeetingTable],
    [teamRoomEntry, TeamRoom],
    [teamRoomEntryV2, TeamRoomV2],
    [supportRoomEntry, SupportRoom],
    [supportRoomEntryV2, SupportRoomV2],
    [serverRoomEntry, ServerRoom],
    [serverRoomEntryV2, ServerRoomV2],
    [serverRoomEntryV3, ServerRoomV3],
    [serverRoomEntryV4, ServerRoomV4],
    [labRoomEntry, LabRoom],
    [labRoomEntryV2, LabRoomV2],
    [receptionRoomEntry, ReceptionRoom],
    [receptionRoomEntryV2, ReceptionRoomV2],
    [receptionRoomEntryV3, ReceptionRoomV3],
    [particlesEntry, Particles],
    [supportDeskEntry, SupportDesk],
    [supportDeskEntryV2, SupportDesk],
    [supportDeskEntryV3, SupportDeskV3],
    [supportDeskEntryV4, SupportDeskV4],
    [clientEntry, Client],
    [clientEntryV2, Client],
    [clientEntryV3, Client],
    [networkRoomEntry, NetworkRoom],
    [receptionCounterEntry, ReceptionCounter],
    [moveEntry, Move],
    [moveEntryV2, Move],
    [moveEntryV3, Move],
    [pathEntry, PathWalk],
    [followArrowEntry, FollowArrow],
    [progressBarEntry, ProgressBar],
    [patternEntry, Pattern],
    // scaffold:elements
  ]),
};
