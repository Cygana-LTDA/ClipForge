import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { useCues } from '../../shared/gesture.tsx';
import { drawSequence } from '../draw.ts';
import { toPathData } from '../path.ts';
import { StrokeLayer, type SvgPath } from '../StrokeLayer.tsx';
import { lyingEdgePath, wideTreeLayout } from './horizontal.ts';
import { boxPath, edgePath, nodeStart, progressFrom, treeArea, treeLayout } from './layout.ts';
import type { TreeContentProps, TreeProps } from './manifest.ts';

export interface TreeViewProps {
  props: TreeContentProps;
  /** Top-left of the tree and its width, in px of the frame. */
  x: number;
  y: number;
  width: number;
  color: string;
  nodeColor: string;
  fontFamily: string;
  frame: number;
  /** Pointer of the props that hold the nodes ('' for the element, '/steps/3/tree' in the template). */
  base: string;
  /** Frame each node starts at; one every `stagger` when absent. */
  starts?: readonly number[];
}

/** The tree at a frame: connectors, boxes and labels. Throws on a node list the layout rejects (never repairs it). */
export function TreeView({ props, x, y, width, color, nodeColor, fontFamily, frame, base, starts }: TreeViewProps) {
  const { horizontal, captionArea } = useScreen();
  const area = treeArea(props, x, y, width);
  const layout = horizontal ? wideTreeLayout(props.nodes, area, captionArea.top) : treeLayout(props.nodes, area);
  if (!layout.ok) throw new Error(`runtime.render_failed: diagram.tree: ${layout.reason}`);
  const timing = { stagger: props.stagger, edgeFrames: props.edgeFrames, nodeFrames: props.nodeFrames };
  const connector = 'lying' in layout && layout.lying ? lyingEdgePath : edgePath;
  const paths: SvgPath[] = [];
  const labels: { index: number; opacity: number }[] = [];
  layout.nodes.forEach((node, i) => {
    const progress = progressFrom(frame - (starts?.[i] ?? nodeStart(i, timing)), node.parent !== null, timing);
    if (node.parent !== null) {
      paths.push({ d: toPathData(drawSequence([connector(layout.nodes[node.parent], node)], progress.edge).strokes), color, width: props.strokeWidth });
    }
    paths.push({ d: toPathData(drawSequence([boxPath(node)], progress.box).strokes), color: nodeColor, width: props.strokeWidth });
    labels.push({ index: i, opacity: progress.label });
  });
  return (
    <>
      <StrokeLayer paths={paths} />
      {labels.map(({ index, opacity }) => {
        if (opacity <= 0) return null;
        const node = layout.nodes[index];
        return (
          <div
            key={index}
            {...textMark({ prop: joinPointer(base, 'nodes', index, 'label'), maxLines: 1 })}
            style={{
              position: 'absolute',
              left: node.left,
              top: node.top,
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
              whiteSpace: 'nowrap',
              opacity,
            }}
          >
            {props.nodes[index].label}
          </div>
        );
      })}
    </>
  );
}

/** diagram.tree v2: a node may wait for its word. */
export function TreeV2({ props }: { props: TreeProps }) {
  const cues = useCues(props.nodes.length, props.cueWords, props.stagger);
  // A line cannot come out of a box that is not there: a child waits for its parent.
  const starts: number[] = [];
  props.nodes.forEach(({ parent }, i) => starts.push(Math.max(cues[i], parent === undefined ? 0 : starts[parent] ?? 0)));
  return <Tree props={props} starts={starts} />;
}

/** diagram.tree v1. */
export function Tree({ props, starts }: { props: TreeProps; starts?: readonly number[] }) {
  return (
    <TreeView
      props={props}
      x={props.x}
      y={props.y}
      width={props.treeWidth}
      color={useColor(props.color)}
      nodeColor={useColor(props.nodeColor)}
      fontFamily={useDiagramFont(props.font)}
      frame={useFrame()}
      base=""
      starts={starts}
    />
  );
}
