/**
 * Arrangement of diagram.flowchart on the horizontal screen (pure): the chart runs left to right. `col` becomes the lane
 * (0 top, 1 middle, 2 bottom), so the branches of a decision sit one above the other in the same step.
 */

import type { Pt } from '../path.ts';
import { effectiveEdges, edgeProblem, type FlowArea, type FlowEdge, type FlowEdgeInput, type FlowLayout, type FlowNodeBox, type FlowNodeInput } from './layout.ts';

/** Below this distance between steps a label of 40 px no longer fits its shape, so the chart continues on a new band. */
const MIN_STEP = 330;
const MAX_STEP = 480;
const STEP_GAP = 110;
const MAX_NODE = 300;
const MAX_DECISION = 360;
/** Extra room between two bands, where the arrow that continues the chart passes. */
const BAND_ROOM = 60;
const LANE_MARGIN = 44;
/** Edge labels: size, and advance of one character of the mono font. */
export const WIDE_EDGE_LABEL = 40;
const LABEL_CHAR = WIDE_EDGE_LABEL * 0.6;

interface Placed extends FlowNodeBox {
  band: number;
  /** Position of the step inside its band. */
  at: number;
}

/**
 * Step of each node, in list order. A node shares the step of the ones before it when its lane is still free there and
 * no edge links them: that is what puts «Sim» and «Não» side by side in time and one above the other on screen.
 */
export function flowSteps(nodes: readonly FlowNodeInput[], edges: readonly FlowEdgeInput[]): number[] {
  const steps: number[] = [];
  let open: number[] = [];
  nodes.forEach((node, i) => {
    const linked = open.some((j) => edges.some((e) => (e.from === i && e.to === j) || (e.from === j && e.to === i)));
    const taken = open.some((j) => nodes[j].col === node.col);
    if (i > 0 && !linked && !taken) open.push(i);
    else open = [i];
    steps.push(i === 0 ? 0 : open.length > 1 ? steps[i - 1] : steps[i - 1] + 1);
  });
  return steps;
}

export function wideFlowLayout(nodes: readonly FlowNodeInput[], edgeInputs: readonly FlowEdgeInput[] | undefined, area: FlowArea): FlowLayout {
  const edgeList = effectiveEdges(nodes.length, edgeInputs);
  const problem = edgeProblem(nodes.length, edgeList);
  if (problem) return { ok: false, reason: problem };

  const steps = flowSteps(nodes, edgeList);
  const stepCount = steps[steps.length - 1] + 1;
  const bandCount = Math.ceil(stepCount / Math.max(1, Math.floor(area.width / MIN_STEP)));
  const perBand = Math.ceil(stepCount / bandCount);
  const pitch = Math.min(MAX_STEP, area.width / perBand);
  const left = area.x + (area.width - pitch * perBand) / 2;
  const nodeWidth = Math.round(Math.min(MAX_NODE, pitch - STEP_GAP));
  const decisionWidth = Math.min(MAX_DECISION, nodeWidth + 34);
  const decisionHeight = Math.round(area.nodeHeight * 1.7);

  // One band keeps its three lanes, used or not, so `col` 1 is always the middle. Several bands keep only the lanes in use.
  const lanes = Array.from({ length: bandCount }, (_, band) => {
    const used = nodes.flatMap((n, i) => (Math.floor(steps[i] / perBand) === band ? [n.col] : []));
    return bandCount === 1 ? { first: 0, count: 3 } : { first: Math.min(...used), count: Math.max(...used) - Math.min(...used) + 1 };
  });
  const rows = lanes.reduce((sum, l) => sum + l.count, 0);
  const slack = 2 * area.rowPitch - (rows - 1) * area.rowPitch - (bandCount - 1) * BAND_ROOM;
  const firstRow = area.y + decisionHeight / 2 + Math.max(0, slack / 2);
  const boxes: Placed[] = nodes.map((node, i) => {
    const band = Math.floor(steps[i] / perBand);
    const at = steps[i] - band * perBand;
    const row = lanes.slice(0, band).reduce((sum, l) => sum + l.count, 0) + node.col - lanes[band].first;
    const decision = node.shape === 'decision';
    return {
      shape: node.shape,
      col: node.col,
      cx: left + (at + 0.5) * pitch,
      cy: firstRow + row * area.rowPitch + band * BAND_ROOM,
      width: decision ? decisionWidth : nodeWidth,
      height: decision ? decisionHeight : area.nodeHeight,
      band,
      at,
    };
  });
  // Forward arrows first: one that comes back does not enter or leave by a vertex a branch already took.
  const forward = edgeList.map((edge) => (edge.to > edge.from ? route(edge, boxes, pitch, []) : null));
  const taken = forward.flatMap((edge) => (edge ? [edge.path[0]] : []));
  return { ok: true, nodes: boxes, edges: edgeList.map((edge, k) => forward[k] ?? route(edge, boxes, pitch, taken)) };
}

const topOf = (n: FlowNodeBox): Pt => ({ x: n.cx, y: n.cy - n.height / 2 });
const bottomOf = (n: FlowNodeBox): Pt => ({ x: n.cx, y: n.cy + n.height / 2 });
const leftOf = (n: FlowNodeBox): Pt => ({ x: n.cx - n.width / 2, y: n.cy });
const rightOf = (n: FlowNodeBox): Pt => ({ x: n.cx + n.width / 2, y: n.cy });

function route(edge: FlowEdgeInput, nodes: readonly Placed[], pitch: number, taken: readonly Pt[]): FlowEdge {
  const a = nodes[edge.from];
  const b = nodes[edge.to];
  const forward = edge.to > edge.from;
  const base = { from: edge.from, to: edge.to, label: edge.label, kind: forward ? ('chain' as const) : ('lane' as const) };
  const labelWidth = (edge.label?.length ?? 0) * LABEL_CHAR;
  const afterA = a.cx + pitch / 2;
  const beforeB = b.cx - pitch / 2;
  const start = rightOf(a);
  const end = leftOf(b);
  // Over the arrow when it fits between the shapes; a longer one goes above them.
  const room = pitch - a.width / 2 - b.width / 2;
  const besideStart: Pt = labelWidth <= room + 8 ? { x: start.x + room / 2, y: start.y - 32 } : { x: start.x + room / 2, y: a.cy - Math.max(a.height, b.height) / 2 - 26 };
  /** No node of the band on this lane from step `from` to step `to`, both included. */
  const free = (lane: number, from: number, to: number) => !nodes.some((n) => n !== a && n !== b && n.band === a.band && n.col === lane && n.at >= from && n.at <= to);

  if (a.band === b.band && b.at > a.at) {
    if (a.col === b.col && free(a.col, a.at + 1, b.at - 1)) return { ...base, path: [start, end], labelAt: besideStart };
    const between = nodes.some((n) => n !== a && n.band === a.band && n.at === a.at && (n.col - a.col) * (n.col - b.col) < 0);
    if (a.shape === 'decision' && a.col !== b.col && !between && free(b.col, a.at, b.at - 1)) {
      const vertex = b.col < a.col ? topOf(a) : bottomOf(a);
      return { ...base, path: [vertex, { x: vertex.x, y: end.y }, end], labelAt: { x: vertex.x + labelWidth / 2 + 16, y: (vertex.y + end.y) / 2 } };
    }
    if (free(a.col, a.at + 1, b.at - 1)) return { ...base, path: [start, { x: beforeB, y: start.y }, { x: beforeB, y: end.y }, end], labelAt: besideStart };
    if (free(b.col, a.at + 1, b.at - 1)) return { ...base, path: [start, { x: afterA, y: start.y }, { x: afterA, y: end.y }, end], labelAt: besideStart };
  }

  if (a.band !== b.band) {
    // Through the corridor between the two bands, entering the target from the left like any other arrow.
    const upper = Math.min(a.band, b.band);
    const bottom = Math.max(...nodes.filter((n) => n.band === upper).map((n) => bottomOf(n).y));
    const top = Math.min(...nodes.filter((n) => n.band === upper + 1).map((n) => topOf(n).y));
    const y = (bottom + top) / 2;
    return { ...base, path: [start, { x: afterA, y: start.y }, { x: afterA, y }, { x: beforeB, y }, { x: beforeB, y: end.y }, end], labelAt: { x: afterA - labelWidth / 2 - 16, y: y - 32 } };
  }

  // Around the shapes of the stretch: below when nothing is under either end, else above, else through the gaps.
  const [lo, hi] = a.at < b.at ? [a.at, b.at] : [b.at, a.at];
  const stretch = nodes.filter((n) => n.band === a.band && n.at >= lo && n.at <= hi);
  const below = Math.max(...stretch.map((n) => bottomOf(n).y)) + LANE_MARGIN;
  const above = Math.min(...stretch.map((n) => topOf(n).y)) - LANE_MARGIN;
  const open = (side: 1 | -1) => ![a, b].some((end) => stretch.some((n) => n.at === end.at && (n.col - end.col) * side > 0));
  // The label sits on the side the arrow does not take.
  const away = (b.cx < a.cx ? 1 : -1) * (labelWidth / 2 + 16);
  for (const [side, y, port] of [[1, below, bottomOf], [-1, above, topOf]] as const) {
    if (!open(side)) continue;
    const [from, to] = [port(a), port(b)];
    const busy = (p: Pt) => taken.some((t) => t.x === p.x && t.y === p.y);
    const leave = busy(from) ? [start, { x: afterA, y: start.y }, { x: afterA, y }] : [from, { x: from.x, y }];
    const enter = busy(to) ? [{ x: beforeB, y }, { x: beforeB, y: end.y }, end] : [{ x: to.x, y }, to];
    return { ...base, path: [...leave, ...enter], labelAt: busy(from) ? besideStart : { x: from.x + away, y: from.y + side * 28 } };
  }
  return { ...base, path: [start, { x: afterA, y: start.y }, { x: afterA, y: below }, { x: beforeB, y: below }, { x: beforeB, y: end.y }, end], labelAt: besideStart };
}
