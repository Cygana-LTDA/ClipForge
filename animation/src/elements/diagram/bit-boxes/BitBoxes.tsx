import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { drawProgress, drawSequence, ramp } from '../draw.ts';
import { toPathData } from '../path.ts';
import { StrokeLayer, type SvgPath } from '../StrokeLayer.tsx';
import { useColorResolver } from '../colors.ts';
import { BOX_DRAW_FRAMES, bitChars, bitLayout, highlightProblem, boxPath, boxStart, HIGHLIGHT_FRAMES, highlightSegments, highlightStart, segmentPath, type BitArea } from './layout.ts';
import type { BitBoxesContentProps, BitBoxesProps } from './manifest.ts';

export interface BitBoxesViewProps {
  props: BitBoxesContentProps;
  x: number;
  y: number;
  width: number;
  color: string;
  /** Resolved color of each highlight (same order as props.highlights). */
  highlightColors: string[];
  fontFamily: string;
  labelFamily: string;
  frame: number;
  /** Pointer of the props that hold the boxes ('' for the element, '/steps/4/bits' in the template). */
  base: string;
}

/** The bit boxes at a frame: boxes, bits, highlight outlines and labels. */
export function BitBoxesView({ props, x, y, width, color, highlightColors, fontFamily, labelFamily, frame, base }: BitBoxesViewProps) {
  const { horizontal } = useScreen();
  const chars = bitChars(props.bits);
  const problem = highlightProblem(chars.length, props.highlights);
  if (problem) throw new Error(`runtime.render_failed: diagram.bit-boxes: ${problem}`);
  const area: BitArea = { x, y, maxWidth: width, boxSize: props.boxSize, gap: props.gap, groupSize: props.groupSize, groupGap: props.groupGap };
  const { boxes } = bitLayout(chars.length, area);
  const timing = { revealFrames: props.revealFrames };
  const paths: SvgPath[] = [];
  boxes.forEach((box, i) => {
    const progress = drawProgress(frame - boxStart(i, timing), BOX_DRAW_FRAMES);
    paths.push({ d: toPathData(drawSequence([boxPath(box, props.boxSize)], progress).strokes), color, width: props.strokeWidth });
  });
  const labels: { k: number; left: number; top: number; opacity: number }[] = [];
  (props.highlights ?? []).forEach((h, k) => {
    const segments = highlightSegments(boxes, h.from, h.to, props.boxSize);
    const start = highlightStart(k, chars.length, timing);
    const progress = drawProgress(frame - start, HIGHLIGHT_FRAMES);
    // The segments of a range that wraps are drawn one after the other with the one progress.
    const drawn = drawSequence(segments.map(segmentPath), progress);
    paths.push({ d: toPathData(drawn.strokes), color: highlightColors[k], width: props.strokeWidth + 1 });
    const last = segments[segments.length - 1];
    const first = segments[0];
    if (h.label !== undefined) labels.push({ k, left: (first.left + first.width / 2 + last.left + last.width / 2) / 2, top: last.top + last.height + 4, opacity: ramp(progress, 0.6, 1) });
  });
  return (
    <>
      <StrokeLayer paths={paths} />
      {boxes.map((box, i) => {
        const opacity = ramp(drawProgress(frame - boxStart(i, timing), BOX_DRAW_FRAMES), 0.5, 1);
        if (opacity <= 0) return null;
        return (
          <div
            key={i}
            {...textMark({ prop: joinPointer(base, 'bits'), maxLines: 1, role: 'secondary' })}
            style={{
              position: 'absolute',
              left: box.left,
              top: box.top,
              width: props.boxSize,
              height: props.boxSize,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color,
              fontFamily,
              fontSize: Math.max(24, Math.round(props.boxSize * 0.5)),
              fontWeight: 700,
              lineHeight: 1,
              opacity,
            }}
          >
            {chars[i]}
          </div>
        );
      })}
      {labels.map(({ k, left, top, opacity }) =>
        opacity <= 0 ? null : (
          <div
            key={`l${k}`}
            {...textMark({ prop: joinPointer(base, 'highlights', k, 'label'), maxLines: 1, role: 'secondary' })}
            style={{
              position: 'absolute',
              left,
              top,
              transform: 'translateX(-50%)',
              color: highlightColors[k],
              fontFamily: labelFamily,
              fontSize: horizontal ? 42 : 38,
              fontWeight: 600,
              lineHeight: 1.1,
              whiteSpace: 'nowrap',
              opacity,
            }}
          >
            {props.highlights?.[k].label}
          </div>
        ),
      )}
    </>
  );
}

/** diagram.bit-boxes v1. */
export function BitBoxes({ props }: { props: BitBoxesProps }) {
  const resolve = useColorResolver();
  return (
    <BitBoxesView
      props={props}
      x={props.x}
      y={props.y}
      width={props.areaWidth}
      color={useColor(props.color)}
      highlightColors={(props.highlights ?? []).map((h) => resolve(h.color))}
      fontFamily={useDiagramFont(props.font)}
      labelFamily={useDiagramFont(props.labelFont)}
      frame={useFrame()}
      base=""
    />
  );
}