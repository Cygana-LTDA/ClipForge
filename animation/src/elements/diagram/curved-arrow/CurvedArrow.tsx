import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { drawProgress } from '../draw.ts';
import { lineLayers, linePath } from '../line.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { toPathData } from '../path.ts';
import { COUNTER_AT, COUNTER_RADIUS, curveMiddle, curvePath } from './geometry.ts';
import type { CurvedArrowProps } from './manifest.ts';

export interface CurvedArrowViewProps {
  props: Omit<CurvedArrowProps, 'color' | 'counterColor' | 'drawFrames'>;
  color: string;
  counterColor: string;
  /** Counter text color, readable on `counterColor`. */
  counterTextColor: string;
  fontFamily: string;
  progress: number;
  /** Text mark of the counter (lint). */
  mark?: TextMark;
}

/** The arrow and its counter badge at a progress (0..1). */
export function CurvedArrowView({ props, color, counterColor, counterTextColor, fontFamily, progress, mark }: CurvedArrowViewProps) {
  const path = linePath(curvePath(props, props.bend), props.hand, `arrow:${props.seed}`);
  const layers = lineLayers(path, props.style, props.strokeWidth, props.arrow, progress);
  const middle = curveMiddle(path);
  // The badge fades in over the next 15% of the draw after the tip passed the middle.
  const badge = props.counter !== undefined ? interpolate(progress, [COUNTER_AT, COUNTER_AT + 0.15], [0, 1]) : 0;
  return (
    <>
      <StrokeLayer
        paths={[
          { d: toPathData(layers.lines), color, width: props.strokeWidth },
          { d: toPathData(layers.heads), color, width: props.strokeWidth },
        ]}
      />
      {props.counter !== undefined && badge > 0 && (
        <div
          style={{
            position: 'absolute',
            left: middle.x - COUNTER_RADIUS,
            top: middle.y - COUNTER_RADIUS,
            width: COUNTER_RADIUS * 2,
            height: COUNTER_RADIUS * 2,
            borderRadius: '50%',
            background: counterColor,
            opacity: badge,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <span {...textMark(mark)} style={{ color: counterTextColor, fontFamily, fontSize: 28, fontWeight: 800, lineHeight: 1, whiteSpace: 'nowrap' }}>
            {props.counter}
          </span>
        </div>
      )}
    </>
  );
}

/** diagram.curved-arrow v1. */
export function CurvedArrow({ props }: { props: CurvedArrowProps }) {
  return (
    <CurvedArrowView
      props={props}
      color={useColor(props.color)}
      counterColor={useColor(props.counterColor)}
      counterTextColor={useColor('bg')}
      fontFamily={useFontFamily('mono')}
      progress={drawProgress(useFrame(), props.drawFrames)}
      mark={{ prop: '/counter', maxLines: 1 }}
    />
  );
}
