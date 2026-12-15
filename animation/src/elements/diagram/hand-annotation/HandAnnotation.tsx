import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { drawProgress } from '../draw.ts';
import { toPathData } from '../path.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { annotationDrawing } from './geometry.ts';
import type { HandAnnotationProps } from './manifest.ts';

export function HandAnnotationView({ props, color, progress }: { props: Omit<HandAnnotationProps, 'color' | 'drawFrames'>; color: string; progress: number }) {
  return <StrokeLayer paths={[{ d: toPathData(annotationDrawing(props.kind, props, props.padding, props.seed, progress).strokes), color, width: props.strokeWidth }]} />;
}

/** diagram.hand-annotation v1. */
export function HandAnnotation({ props }: { props: HandAnnotationProps }) {
  return <HandAnnotationView props={props} color={useColor(props.color)} progress={drawProgress(useFrame(), props.drawFrames)} />;
}
