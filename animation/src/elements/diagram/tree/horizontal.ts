/**
 * Arrangement of diagram.tree on the horizontal screen (pure). A wide tree goes from top to bottom, with the leaves side
 * by side. With too many leaves or levels for that, it goes from left to right: the levels take the width and the
 * leaves stack, so every label keeps a box it fits in.
 */

import type { Pt } from '../path.ts';
import { layeredNodes, treeSlots, type TreeArea, type TreeLayout, type TreeNodeBox, type TreeNodeInput } from './layout.ts';

/** Narrowest slot of a leaf that still takes a label of 40 px. */
const MIN_SLOT = 230;
const MAX_STANDING_LEVELS = 4;
/** Closest rows of a tree lying down, and its narrowest box. */
const MIN_ROW = 62;
const MIN_NODE_WIDTH = 160;

export type WideTreeLayout = Extract<TreeLayout, { ok: true }> & { lying: boolean };

/** `floor`: where the tree should end, the top of the caption band. */
export function wideTreeLayout(nodes: readonly TreeNodeInput[], area: TreeArea, floor: number): WideTreeLayout | Extract<TreeLayout, { ok: false }> {
  const slots = treeSlots(nodes);
  if (!slots.ok) return slots;
  const levels = Math.max(...slots.depth) + 1;
  if (area.width / slots.leaves >= MIN_SLOT && levels <= MAX_STANDING_LEVELS) return { ok: true, nodes: layeredNodes(slots, area), lying: false };

  const nodeWidth = Math.min(area.maxNodeWidth, Math.floor((area.width - (levels - 1) * area.levelGap) / levels));
  if (nodeWidth < MIN_NODE_WIDTH) return { ok: false, reason: `a árvore tem ${levels} níveis e não cabe em ${area.width} px de largura; use menos níveis, uma área mais larga ou um levelGap menor.` };
  const row = Math.max(MIN_ROW, Math.min(area.nodeHeight + 24, (floor - area.y) / slots.leaves));
  const height = Math.round(Math.min(area.nodeHeight, row - 12));
  // The levels spread over the width, up to a gap where a connector still reads as short.
  const gap = levels === 1 ? 0 : Math.min(area.levelGap * 2.5, (area.width - levels * nodeWidth) / (levels - 1));
  const left = area.x + (area.width - levels * nodeWidth - (levels - 1) * gap) / 2;
  return {
    ok: true,
    lying: true,
    nodes: nodes.map((_, i) => ({
      left: Math.round(left + slots.depth[i] * (nodeWidth + gap)),
      top: Math.round(area.y + (slots.slot[i] + 0.5) * row - height / 2),
      width: nodeWidth,
      height,
      depth: slots.depth[i],
      parent: slots.parents[i],
    })),
  };
}

/** Connector of a tree lying down: from the right of the parent to the left of the child (across, along, across). */
export function lyingEdgePath(parent: TreeNodeBox, child: TreeNodeBox): Pt[] {
  const from = { x: parent.left + parent.width, y: parent.top + parent.height / 2 };
  const to = { x: child.left, y: child.top + child.height / 2 };
  const midX = (from.x + to.x) / 2;
  return from.y === to.y ? [from, to] : [from, { x: midX, y: from.y }, { x: midX, y: to.y }, to];
}
