import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { drawProgress } from '../draw.ts';
import { lineLayers, linePath } from '../line.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { toPathData } from '../path.ts';
import type { LineDrawProps } from './manifest.ts';

/** The drawn line as SVG, at a progress (shared by the element and the template). */
export function LineDrawView({ props, color, progress }: { props: Omit<LineDrawProps, 'color' | 'drawFrames'>; color: string; progress: number }) {
  const layers = lineLayers(linePath(props.points, props.hand, `line:${props.seed}`), props.style, props.strokeWidth, props.arrow, progress);
  return (
    <StrokeLayer
      paths={[
        { d: toPathData(layers.lines), color, width: props.strokeWidth },
        { d: toPathData(layers.heads), color, width: props.strokeWidth },
      ]}
    />
  );
}

/** diagram.line-draw v1. */
export function LineDraw({ props }: { props: LineDrawProps }) {
  const color = useColor(props.color);
  return <LineDrawView props={props} color={color} progress={drawProgress(useFrame(), props.drawFrames)} />;
}
