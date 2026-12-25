/** Pure layout, routing and timeline of diagram.flowchart (no React), in px of the frame. */

import { drawProgress, type DrawEvent } from '../draw.ts';
import { roundedRectPoints, type Pt } from '../path.ts';

export const FLOW_SHAPES = ['start', 'process', 'decision', 'end'] as const;
export type FlowShape = (typeof FLOW_SHAPES)[number];

export interface FlowNodeInput {
  label: string;
  shape: FlowShape;
  /** Column 0..2 (left, center, right); a branch of a decision goes to a side column. */
  col: number;
}

export interface FlowEdgeInput {
  from: number;
  to: number;
  label?: string;
}

export interface FlowArea {
  x: number;
  y: number;
  width: number;
  /** Distance between the centers of two consecutive rows. */
  rowPitch: number;
  nodeHeight: number;
}

export interface FlowNodeBox {
  shape: FlowShape;
  col: number;
  cx: number;
  cy: number;
  width: number;
  height: number;
}

export type FlowLayout = { ok: true; nodes: FlowNodeBox[]; edges: FlowEdge[] } | { ok: false; reason: string };

export interface FlowEdge {
  from: number;
  to: number;
  label?: string;
  /** Route from the source to the target (ends on the target's border). */
  path: Pt[];
  /** Where the label sits. */
  labelAt: Pt;
  /** `lane`: routed around the nodes on the right; `chain`: a normal step down. */
  kind: 'chain' | 'lane';
}

const NODE_WIDTH: Record<FlowShape, number> = { start: 230, process: 270, decision: 300, end: 230 };
const LANE_MARGIN = 56;

/** Edges of the chart: the given list, or each node to the next when none is given. */
export function effectiveEdges(count: number, edges: readonly FlowEdgeInput[] | undefined): FlowEdgeInput[] {
  if (edges !== undefined) return edges.map((e) => ({ ...e }));
  return Array.from({ length: Math.max(0, count - 1) }, (_, i) => ({ from: i, to: i + 1 }));
}

/** What a prop schema cannot say of the edges: both ends exist and differ. Null when valid. */
export function edgeProblem(count: number, edges: readonly FlowEdgeInput[]): string | null {
  for (const [k, edge] of edges.entries()) {
    for (const end of ['from', 'to'] as const) {
      if (!Number.isInteger(edge[end]) || edge[end] < 0 || edge[end] >= count) return `a ligação ${k} tem ${end} ${edge[end]}; precisa ser o índice de um nó (0 a ${count - 1}).`;
    }
    if (edge.from === edge.to) return `a ligação ${k} liga o nó ${edge.from} a ele mesmo.`;
  }
  return null;
}

export function flowLayout(nodes: readonly FlowNodeInput[], edgeInputs: readonly FlowEdgeInput[] | undefined, area: FlowArea): FlowLayout {
  const edgeList = effectiveEdges(nodes.length, edgeInputs);
  const problem = edgeProblem(nodes.length, edgeList);
  if (problem) return { ok: false, reason: problem };
  const centers = [0, 1, 2].map((col) => area.x + (area.width * (2 * col + 1)) / 6);
  const boxes: FlowNodeBox[] = nodes.map((node, i) => {
    const height = node.shape === 'decision' ? Math.round(area.nodeHeight * 1.55) : area.nodeHeight;
    return { shape: node.shape, col: node.col, cx: centers[node.col] ?? centers[1], cy: area.y + area.nodeHeight / 2 + i * area.rowPitch, width: NODE_WIDTH[node.shape], height };
  });
  const edges = edgeList.map((edge) => routeEdge(edge, boxes));
  return { ok: true, nodes: boxes, edges };
}

const top = (n: FlowNodeBox): Pt => ({ x: n.cx, y: n.cy - n.height / 2 });
const bottom = (n: FlowNodeBox): Pt => ({ x: n.cx, y: n.cy + n.height / 2 });
const left = (n: FlowNodeBox): Pt => ({ x: n.cx - n.width / 2, y: n.cy });
const right = (n: FlowNodeBox): Pt => ({ x: n.cx + n.width / 2, y: n.cy });

function routeEdge(edge: FlowEdgeInput, nodes: readonly FlowNodeBox[]): FlowEdge {
  const a = nodes[edge.from];
  const b = nodes[edge.to];
  const base = { from: edge.from, to: edge.to, label: edge.label };
  if (edge.to === edge.from + 1) {
    // Step down. A decision leaves by its side vertex when its target sits in another column.
    if (a.shape === 'decision' && a.col !== b.col) {
      const start = b.col < a.col ? left(a) : right(a);
      const end = top(b);
      return { ...base, kind: 'chain', path: [start, { x: end.x, y: start.y }, end], labelAt: { x: (start.x + end.x) / 2, y: start.y - 26 } };
    }
    const start = bottom(a);
    const end = top(b);
    if (a.cx === b.cx) return { ...base, kind: 'chain', path: [start, end], labelAt: { x: start.x + 34, y: (start.y + end.y) / 2 } };
    const midY = (start.y + end.y) / 2;
    return { ...base, kind: 'chain', path: [start, { x: start.x, y: midY }, { x: end.x, y: midY }, end], labelAt: { x: start.x + 34, y: (start.y + midY) / 2 } };
  }
  // Backward or skipping edge: leave by the right side, run down/up a lane right of every node in between, enter the target from the right.
  const [lo, hi] = edge.from < edge.to ? [edge.from, edge.to] : [edge.to, edge.from];
  const laneX = Math.max(...nodes.slice(lo, hi + 1).map((n) => right(n).x)) + LANE_MARGIN;
  const start = right(a);
  const end = right(b);
  return { ...base, kind: 'lane', path: [start, { x: laneX, y: start.y }, { x: laneX, y: end.y }, end], labelAt: { x: start.x + 30, y: start.y - 26 } };
}

export function nodePath(node: FlowNodeBox): Pt[] {
  const l = node.cx - node.width / 2;
  const t = node.cy - node.height / 2;
  if (node.shape === 'decision') {
    return [
      { x: node.cx, y: t },
      { x: node.cx + node.width / 2, y: node.cy },
      { x: node.cx, y: t + node.height },
      { x: l, y: node.cy },
      { x: node.cx, y: t },
    ];
  }
  return roundedRectPoints(l, t, node.width, node.height, node.shape === 'process' ? 12 : node.height / 2, 7);
}

export interface FlowTiming {
  nodeFrames: number;
  edgeFrames: number;
}

/** Frames between the start of one node and the next. */
export const pitch = (timing: FlowTiming): number => timing.nodeFrames + timing.edgeFrames;

export function nodeStart(index: number, timing: FlowTiming): number {
  return index * pitch(timing);
}

/**
 * Start of an edge: a step down enters its target right after the source is
 * complete; a lane edge waits until both of its nodes exist.
 */
export function edgeStart(edge: Pick<FlowEdge, 'from' | 'to' | 'kind'>, timing: FlowTiming): number {
  if (edge.kind === 'chain') return nodeStart(edge.to, timing) - timing.edgeFrames;
  return nodeStart(Math.max(edge.from, edge.to), timing) + timing.nodeFrames;
}

export function flowDuration(layout: Extract<FlowLayout, { ok: true }>, timing: FlowTiming): number {
  const lastNode = nodeStart(layout.nodes.length - 1, timing) + timing.nodeFrames;
  const lastEdge = layout.edges.reduce((max, e) => Math.max(max, edgeStart(e, timing) + timing.edgeFrames), 0);
  return Math.max(1, lastNode, lastEdge);
}

/** Every stroke of the chart with its time window (pencil tip and tests). */
export function flowEvents(layout: Extract<FlowLayout, { ok: true }>, timing: FlowTiming): DrawEvent[] {
  return [
    ...layout.nodes.map((n, i) => ({ start: nodeStart(i, timing), frames: timing.nodeFrames, path: nodePath(n) })),
    ...layout.edges.map((e) => ({ start: edgeStart(e, timing), frames: timing.edgeFrames, path: e.path })),
  ];
}

export function flowProgress(frame: number, start: number, frames: number): number {
  return drawProgress(frame - start, frames);
}

/** Layout area of a flowchart placed at (x, y) and `width` px wide. */
export function flowArea(props: { rowPitch: number; nodeHeight: number }, x: number, y: number, width: number): FlowArea {
  return { x, y, width, rowPitch: props.rowPitch, nodeHeight: props.nodeHeight };
}
