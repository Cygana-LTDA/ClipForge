/** Pure layout and timeline of diagram.tree (no React), in px of the frame. */

import { drawProgress, drawSequence } from '../draw.ts';
import { pointOnPolyline, roundedRectPoints, type PointOn, type Pt } from '../path.ts';

export interface TreeNodeInput {
  label: string;
  /** Index of the parent in `nodes`; it must come BEFORE the child. Absent = root. */
  parent?: number;
}

export interface TreeNodeBox {
  left: number;
  top: number;
  width: number;
  height: number;
  depth: number;
  parent: number | null;
}

export interface TreeArea {
  x: number;
  y: number;
  width: number;
  nodeHeight: number;
  /** Vertical gap between a row of nodes and the next. */
  levelGap: number;
  maxNodeWidth: number;
}

export type TreeLayout = { ok: true; nodes: TreeNodeBox[] } | { ok: false; reason: string };

/**
 * Layered layout: leaves take equal slots left to right (depth-first, in list
 * order), a parent is centered over its first and last child, and each depth
 * is one row. The cross-field rules a prop schema cannot express are checked
 * here and reported, never repaired: a parent must be an integer index of an
 * EARLIER node (which also rules out cycles).
 */
export function treeLayout(nodes: readonly TreeNodeInput[], area: TreeArea): TreeLayout {
  const slots = treeSlots(nodes);
  return slots.ok ? { ok: true, nodes: layeredNodes(slots, area) } : slots;
}

/** Place of each node before any measure, the same in both screens. */
export interface TreeSlots {
  ok: true;
  parents: (number | null)[];
  depth: number[];
  /** Position among the leaves; fractional for a parent. */
  slot: number[];
  leaves: number;
}

export function treeSlots(nodes: readonly TreeNodeInput[]): TreeSlots | Extract<TreeLayout, { ok: false }> {
  const parents: (number | null)[] = [];
  for (let i = 0; i < nodes.length; i++) {
    const parent = nodes[i].parent;
    if (parent === undefined) {
      parents.push(null);
      continue;
    }
    if (!Number.isInteger(parent) || parent < 0 || parent >= i) {
      return { ok: false, reason: `o nó ${i} ("${nodes[i].label}") tem parent ${parent}; precisa ser o índice de um nó anterior (0 a ${i - 1}).` };
    }
    parents.push(parent);
  }
  const children: number[][] = nodes.map(() => []);
  parents.forEach((parent, i) => {
    if (parent !== null) children[parent].push(i);
  });
  const roots = parents.flatMap((parent, i) => (parent === null ? [i] : []));
  if (roots.length === 0) return { ok: false, reason: 'a árvore não tem raiz (nenhum nó sem parent).' };

  const depth: number[] = nodes.map(() => 0);
  parents.forEach((parent, i) => {
    if (parent !== null) depth[i] = depth[parent] + 1;
  });

  // Slot (column index, fractional for parents) of each node.
  const slot: number[] = nodes.map(() => 0);
  let nextLeaf = 0;
  const place = (index: number): void => {
    if (children[index].length === 0) {
      slot[index] = nextLeaf++;
      return;
    }
    for (const child of children[index]) place(child);
    slot[index] = (slot[children[index][0]] + slot[children[index][children[index].length - 1]]) / 2;
  };
  for (const root of roots) place(root);

  return { ok: true, parents, depth, slot, leaves: nextLeaf };
}

/** The tree standing: one row per depth, leaves in equal slots of the width. */
export function layeredNodes({ parents, depth, slot, leaves }: TreeSlots, area: TreeArea): TreeNodeBox[] {
  const slotWidth = area.width / Math.max(1, leaves);
  const nodeWidth = Math.round(Math.max(40, Math.min(area.maxNodeWidth, slotWidth - 16)));
  return parents.map((parent, i) => ({
    left: Math.round(area.x + (slot[i] + 0.5) * slotWidth - nodeWidth / 2),
    top: area.y + depth[i] * (area.nodeHeight + area.levelGap),
    width: nodeWidth,
    height: area.nodeHeight,
    depth: depth[i],
    parent,
  }));
}

/** Height of the whole tree, px. */
export function treeHeight(layout: Extract<TreeLayout, { ok: true }>): number {
  return layout.nodes.reduce((max, n) => Math.max(max, n.top + n.height), 0) - layout.nodes.reduce((min, n) => Math.min(min, n.top), Infinity);
}

export interface TreeTiming {
  /** Frames between the start of one node and the next. */
  stagger: number;
  /** Frames the connector takes to draw. */
  edgeFrames: number;
  /** Frames the node's box takes to draw. */
  nodeFrames: number;
}

/** Frame at which node `index` starts (its connector begins to draw). */
export function nodeStart(index: number, timing: TreeTiming): number {
  return index * timing.stagger;
}

/** Natural length of the whole drawing, frames. */
export function treeDuration(count: number, timing: TreeTiming): number {
  return Math.max(1, (count - 1) * timing.stagger + timing.edgeFrames + timing.nodeFrames);
}

/** Connector polyline from the parent's bottom to the child's top (down, across, down). */
export function edgePath(parent: TreeNodeBox, child: TreeNodeBox): Pt[] {
  const fromX = parent.left + parent.width / 2;
  const fromY = parent.top + parent.height;
  const toX = child.left + child.width / 2;
  const midY = (fromY + child.top) / 2;
  return fromX === toX
    ? [
        { x: fromX, y: fromY },
        { x: toX, y: child.top },
      ]
    : [
        { x: fromX, y: fromY },
        { x: fromX, y: midY },
        { x: toX, y: midY },
        { x: toX, y: child.top },
      ];
}

export function boxPath(node: TreeNodeBox): Pt[] {
  return roundedRectPoints(node.left, node.top, node.width, node.height, 14, 5);
}

export interface NodeProgress {
  edge: number;
  box: number;
  /** 0..1 label opacity: fades in as the box closes. */
  label: number;
}

export function nodeProgress(frame: number, index: number, hasEdge: boolean, timing: TreeTiming): NodeProgress {
  const local = frame - nodeStart(index, timing);
  const edge = hasEdge ? drawProgress(local, timing.edgeFrames) : 1;
  const box = drawProgress(local - (hasEdge ? timing.edgeFrames : 0), timing.nodeFrames);
  return { edge: local < 0 ? 0 : edge, box, label: Math.max(0, Math.min(1, (box - 0.5) / 0.5)) };
}

/** Pencil tip: the end of the connector or box being drawn by the latest node that started (null before the first). */
export function treeHead(layout: Extract<TreeLayout, { ok: true }>, frame: number, timing: TreeTiming): PointOn | null {
  let latest = -1;
  for (let i = 0; i < layout.nodes.length; i++) if (frame >= nodeStart(i, timing)) latest = i;
  if (latest < 0) return null;
  const node = layout.nodes[latest];
  const progress = nodeProgress(frame, latest, node.parent !== null, timing);
  if (node.parent !== null && progress.edge < 1) {
    const sequence = drawSequence([edgePath(layout.nodes[node.parent], node)], progress.edge);
    return sequence.head;
  }
  const head = drawSequence([boxPath(node)], progress.box).head;
  return head ?? pointOnPolyline(boxPath(node), 0);
}

/** Layout area of a tree placed at (x, y) and `width` px wide. */
export function treeArea(props: { nodeHeight: number; levelGap: number; maxNodeWidth: number }, x: number, y: number, width: number): TreeArea {
  return { x, y, width, nodeHeight: props.nodeHeight, levelGap: props.levelGap, maxNodeWidth: props.maxNodeWidth };
}
