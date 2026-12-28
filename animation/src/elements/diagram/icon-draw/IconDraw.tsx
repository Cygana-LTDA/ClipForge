import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { drawProgress } from '../draw.ts';
import { toPathData } from '../path.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { iconDrawing } from './icons.ts';
import type { IconDrawProps } from './manifest.ts';

/** The label shows up over the last 25% of the draw. */
export const LABEL_FROM = 0.75;

export function IconDrawView({
  props,
  color,
  fontFamily,
  progress,
  mark,
  version,
}: {
  props: Omit<IconDrawProps, 'color' | 'drawFrames'>;
  color: string;
  fontFamily: string;
  progress: number;
  mark?: TextMark;
  version?: number;
}) {
  const drawing = iconDrawing(props, progress, version);
  const labelOpacity = interpolate(progress, [LABEL_FROM, 1], [0, 1]);
  return (
    <>
      <StrokeLayer paths={[{ d: toPathData(drawing.strokes), color, width: props.strokeWidth }]} />
      {props.label !== undefined && labelOpacity > 0 && (
        <div
          {...textMark(mark)}
          style={{
            position: 'absolute',
            left: props.x + props.size / 2,
            top: props.y + props.size + 10,
            transform: 'translateX(-50%)',
            color,
            fontFamily,
            fontSize: props.labelSize,
            fontWeight: 600,
            lineHeight: 1.1,
            whiteSpace: 'nowrap',
            opacity: labelOpacity,
          }}
        >
          {props.label}
        </div>
      )}
    </>
  );
}

/**
 * diagram.icon-draw v1. The drawing starts from nothing on frame 0, so with `drawFrames` 1 that frame would be empty and
 * the icon would blink at the cut: 1 is drawn at once, like 0.
 */
export function IconDraw({ props }: { props: IconDrawProps }) {
  return useIconDraw(props, 1);
}

/** diagram.icon-draw v2: v1 with the base of the laptop closed. */
export function IconDrawV2({ props }: { props: IconDrawProps }) {
  return useIconDraw(props, 2);
}

function useIconDraw(props: IconDrawProps, version: number) {
  return (
    <IconDrawView
      props={props}
      color={useColor(props.color)}
      fontFamily={useDiagramFont(props.font)}
      progress={drawProgress(useFrame(), props.drawFrames === 1 ? 0 : props.drawFrames)}
      mark={{ prop: '/label', maxLines: 1 }}
      version={version}
    />
  );
}
