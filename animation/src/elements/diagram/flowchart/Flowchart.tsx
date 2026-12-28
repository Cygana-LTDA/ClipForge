import { useColor, useDiagramFont, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { arrowSize, drawSequence, ramp } from '../draw.ts';
import { arrowWings, toPathData } from '../path.ts';
import { StrokeLayer, type SvgPath } from '../StrokeLayer.tsx';
import { WIDE_EDGE_LABEL, wideFlowLayout } from './horizontal.ts';
import { edgeStart, flowArea, flowLayout, flowProgress, nodePath, nodeStart } from './layout.ts';
import type { FlowchartContentProps, FlowchartProps } from './manifest.ts';

export interface FlowchartViewProps {
  props: FlowchartContentProps;
  x: number;
  y: number;
  width: number;
  color: string;
  nodeColor: string;
  labelColor: string;
  fontFamily: string;
  monoFamily: string;
  frame: number;
  /** Pointer of the props that hold the chart ('' for the element, '/steps/2/flowchart' in the template). */
  base: string;
}

/** The flowchart at a frame. Throws on nodes/edges the layout rejects (never repairs them). */
export function FlowchartView({ props, x, y, width, color, nodeColor, labelColor, fontFamily, monoFamily, frame, base }: FlowchartViewProps) {
  const { horizontal } = useScreen();
  const layout = (horizontal ? wideFlowLayout : flowLayout)(props.nodes, props.edges, flowArea(props, x, y, width));
  if (!layout.ok) throw new Error(`runtime.render_failed: diagram.flowchart: ${layout.reason}`);
  const timing = { nodeFrames: props.nodeFrames, edgeFrames: props.edgeFrames };
  const paths: SvgPath[] = [];
  layout.nodes.forEach((node, i) => {
    const progress = flowProgress(frame, nodeStart(i, timing), timing.nodeFrames);
    paths.push({ d: toPathData(drawSequence([nodePath(node)], progress).strokes), color: nodeColor, width: props.strokeWidth });
  });
  layout.edges.forEach((edge) => {
    const progress = flowProgress(frame, edgeStart(edge, timing), timing.edgeFrames);
    const drawn = drawSequence([edge.path], progress);
    paths.push({ d: toPathData(drawn.strokes), color, width: props.strokeWidth });
    // The arrowhead rides the tip of the arrow as it is drawn.
    if (drawn.head) paths.push({ d: toPathData([arrowWings(drawn.head, arrowSize(props.strokeWidth))]), color, width: props.strokeWidth });
  });
  return (
    <>
      <StrokeLayer paths={paths} />
      {layout.nodes.map((node, i) => {
        const opacity = ramp(flowProgress(frame, nodeStart(i, timing), timing.nodeFrames), 0.5, 1);
        if (opacity <= 0) return null;
        return (
          <div
            key={`n${i}`}
            {...textMark({ prop: joinPointer(base, 'nodes', i, 'label'), maxLines: horizontal ? 2 : 1, role: 'secondary' })}
            style={{
              position: 'absolute',
              left: node.cx - node.width / 2,
              top: node.cy - node.height / 2,
              width: node.width,
              height: node.height,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color,
              fontFamily,
              fontSize: props.size,
              fontWeight: 600,
              lineHeight: 1,
              whiteSpace: horizontal ? 'normal' : 'nowrap',
              opacity,
              // The label may take two lines: the shape is narrower than in the vertical and the text is larger.
              ...(horizontal ? { boxSizing: 'border-box', textAlign: 'center', padding: `0 ${node.shape === 'decision' ? Math.round(node.width * 0.18) : 12}px` } : {}),
            }}
          >
            {props.nodes[i].label}
          </div>
        );
      })}
      {layout.edges.map((edge, k) => {
        if (edge.label === undefined) return null;
        const opacity = ramp(flowProgress(frame, edgeStart(edge, timing), timing.edgeFrames), 0.6, 1);
        if (opacity <= 0) return null;
        return (
          <div
            key={`e${k}`}
            {...textMark({ prop: joinPointer(base, 'edges', k, 'label'), maxLines: 1, role: 'secondary' })}
            style={{
              position: 'absolute',
              left: edge.labelAt.x,
              top: edge.labelAt.y,
              transform: 'translate(-50%, -50%)',
              color: labelColor,
              fontFamily: monoFamily,
              fontSize: horizontal ? WIDE_EDGE_LABEL : 26,
              fontWeight: 700,
              lineHeight: 1,
              whiteSpace: 'nowrap',
              opacity,
            }}
          >
            {edge.label}
          </div>
        );
      })}
    </>
  );
}

/** diagram.flowchart v1. */
export function Flowchart({ props }: { props: FlowchartProps }) {
  return (
    <FlowchartView
      props={props}
      x={props.x}
      y={props.y}
      width={props.flowWidth}
      color={useColor(props.color)}
      nodeColor={useColor(props.nodeColor)}
      labelColor={useColor(props.labelColor)}
      fontFamily={useDiagramFont(props.font)}
      monoFamily={useFontFamily('mono')}
      frame={useFrame()}
      base=""
    />
  );
}
