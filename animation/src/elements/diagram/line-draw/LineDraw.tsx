import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { drawProgress } from '../draw.ts';
import { lineLayers, linePath } from '../line.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { toPathData } from '../path.ts';
import type { LineDrawProps, LineDrawPropsV2 } from './manifest.ts';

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

/** diagram.line-draw v2: the same geometry stroked twice, the wider one behind. */
export function LineDrawV2({ props }: { props: LineDrawPropsV2 }) {
  const color = useColor(props.color);
  const outline = useColor(props.outlineColor);
  const progress = drawProgress(useFrame(), props.drawFrames);
  const { lines, heads } = lineLayers(linePath(props.points, props.hand, `line:${props.seed}`), props.style, props.strokeWidth, props.arrow, progress);
  const strokes = [toPathData(lines), toPathData(heads)];
  return (
    <StrokeLayer
      paths={[
        ...(props.outlineWidth > 0 ? strokes.map((d) => ({ d, color: outline, width: props.strokeWidth + 2 * props.outlineWidth })) : []),
        ...strokes.map((d) => ({ d, color, width: props.strokeWidth })),
      ]}
    />
  );
}

/** diagram.line-draw v1. */
export function LineDraw({ props }: { props: LineDrawProps }) {
  const color = useColor(props.color);
  return <LineDrawView props={props} color={color} progress={drawProgress(useFrame(), props.drawFrames)} />;
}
