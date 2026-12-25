import { FootnoteView } from '../../../elements/label/source-footnote/FootnoteView.tsx';
import { BorderLines, FeatherMask, FullFrameSvg, MAP_FEATHER, LandFill, useProjection, useSvgId } from '../../../elements/map/MapCommon.tsx';
import { TerritoryLayer } from '../../../elements/map/territory-morph/TerritoryMorph.tsx';
import { morphState } from '../../../elements/map/timing.ts';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { repaintKey } from '../../../elements/text/shared/repaint.ts';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import type { MapsTimelineProps, TimelineKeyframe } from './manifest.ts';

/**
 * Zones (1080 × 1920): year centered at y 430 in the upper third (its box,
 * even during the 1.06 pop, stays below the conservative top margin of 290),
 * its label at 556, the map at 650–1410 and the source line at 1440 (75%).
 */
export const TIMELINE_LAYOUT = {
  yearY: 430,
  yearSize: 210,
  labelTop: 556,
  labelSize: 40,
  map: { left: 60, top: 650, right: 1020, bottom: 1410 },
  outlineWidth: 4,
  borderWidth: 3,
  footnoteTop: 1440,
  footnoteSize: 26,
} as const;

/**
 * Horizontal (1920 × 1080): year and label in a column on the left, the map
 * on the right running to the top and right edges and fading out above the
 * caption band and beside the column, the source line below the band. The year
 * stays put when a keyframe has no label.
 */
export const TIMELINE_LAYOUT_HORIZONTAL = {
  ...TIMELINE_LAYOUT,
  column: { left: 96, width: 700 },
  yearY: 320,
  yearSize: 240,
  labelTop: 468,
  labelSize: 52,
  map: { left: 800, top: 0, right: 1920, bottom: 728 },
  footnoteTop: 924,
  footnoteSize: 40,
} as const;

/**
 * Year shown at a morph state: during the cross-fade it counts from the
 * previous keyframe's year to the new one (rounded), then holds.
 */
export function displayedYear(keyframes: readonly TimelineKeyframe[], index: number, mix: number): number {
  const year = keyframes[index].year;
  if (index === 0 || mix >= 1) return year;
  const previous = keyframes[index - 1].year;
  return Math.round(previous + (year - previous) * mix);
}

/** Countries to frame when `focus` is absent: every country of every keyframe, sorted. */
export function defaultFocus(keyframes: readonly TimelineKeyframe[]): string[] {
  return [...new Set(keyframes.flatMap((k) => k.codes.map((c) => c.toUpperCase())))].sort();
}

/** maps.timeline v1. */
export function MapsTimeline({ props }: { props: MapsTimelineProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const { horizontal } = useScreen();
  const L = horizontal ? TIMELINE_LAYOUT_HORIZONTAL : TIMELINE_LAYOUT;
  const { left, width } = TIMELINE_LAYOUT_HORIZONTAL.column;
  const background = useColor(props.background);
  const color = useColor(props.color);
  const outline = useColor(props.outlineColor);
  const land = useColor(props.landColor);
  const border = useColor(props.borderColor);
  const fg = useColor('fg');
  const labelColor = useColor(props.labelColor);
  const muted = useColor('muted');
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const projection = useProjection(props.projection, props.focus && props.focus.length > 0 ? props.focus : defaultFocus(props.keyframes), L.map, MAP_FEATHER);
  const clipId = useSvgId('timeline-clip');
  const state = morphState(frame, props.keyframes.length, durationInFrames, props.transitionFrames);
  const keyframe = props.keyframes[state.index];
  // A short pop of the year when it changes (scale 1.06 → 1 during the cross-fade).
  const pop = state.index > 0 ? 1 + 0.06 * (1 - state.mix) : 1;
  return (
    <div style={{ position: 'absolute', inset: 0, background }}>
      <FullFrameSvg>
        <defs>
          <FeatherMask id={clipId} box={L.map} feather={MAP_FEATHER} />
        </defs>
        <g mask={`url(#${clipId})`}>
          <LandFill projection={projection} color={land} />
          <TerritoryLayer projection={projection} keyframes={props.keyframes} state={state} part="fill" color={color} outlineColor={outline} outlineWidth={L.outlineWidth} />
          <BorderLines projection={projection} color={border} width={L.borderWidth} />
          <TerritoryLayer projection={projection} keyframes={props.keyframes} state={state} part="outline" color={color} outlineColor={outline} outlineWidth={L.outlineWidth} />
        </g>
      </FullFrameSvg>
      <div
        key={repaintKey(horizontal, pop)}
        {...textMark({ prop: `/keyframes/${state.index}/year`, maxLines: 1 })}
        style={{
          position: 'absolute',
          ...(horizontal ? { left, width } : { left: 0, right: 0 }),
          top: L.yearY - L.yearSize / 2,
          height: L.yearSize,
          textAlign: horizontal ? 'left' : 'center',
          fontFamily: display,
          fontSize: L.yearSize,
          fontWeight: 900,
          fontStyle: 'italic',
          lineHeight: 1,
          color: fg,
          transform: `scale(${pop})`,
          whiteSpace: 'nowrap',
          ...(horizontal ? { transformOrigin: 'left center' } : {}),
        }}
      >
        {displayedYear(props.keyframes, state.index, state.mix)}
      </div>
      {keyframe.label !== undefined && (
        <div
          {...textMark({ prop: `/keyframes/${state.index}/label`, maxLines: horizontal ? 2 : 1 })}
          style={{ position: 'absolute', ...(horizontal ? { left, width, lineHeight: 1.15 } : { left: 130, right: 130 }), top: L.labelTop, textAlign: horizontal ? 'left' : 'center', fontFamily: display, fontSize: L.labelSize, fontWeight: 700, letterSpacing: '0.04em', textTransform: 'uppercase', color: labelColor, whiteSpace: horizontal ? 'normal' : 'nowrap', opacity: state.index > 0 ? state.mix : 1 }}
        >
          {keyframe.label}
        </div>
      )}
      <FootnoteView text={props.source} top={L.footnoteTop} size={L.footnoteSize} color={muted} fontFamily={body} mark={{ prop: '/source', role: 'secondary', maxLines: 2 }} />
    </div>
  );
}
