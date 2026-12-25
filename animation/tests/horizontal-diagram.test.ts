// The diagrams on the horizontal screen: where each arrangement puts its shapes and arrows (no React, no browser).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { flowSteps, wideFlowLayout } from '../src/elements/diagram/flowchart/horizontal.ts';
import { flowArea, type FlowEdge, type FlowNodeBox, type FlowNodeInput } from '../src/elements/diagram/flowchart/layout.ts';
import { columnWeights, tableGeometry } from '../src/elements/diagram/table-draw/layout.ts';
import { lyingEdgePath, wideTreeLayout } from '../src/elements/diagram/tree/horizontal.ts';
import { treeArea } from '../src/elements/diagram/tree/layout.ts';

const node = (col = 1, shape: FlowNodeInput['shape'] = 'process'): FlowNodeInput => ({ label: 'nó', shape, col });
const area = flowArea({ rowPitch: 190, nodeHeight: 110 }, 96, 104, 1728);
const layoutOf = (nodes: FlowNodeInput[], edges?: Parameters<typeof wideFlowLayout>[1]) => {
  const layout = wideFlowLayout(nodes, edges, area);
  assert.ok(layout.ok);
  return layout;
};

/** Shapes, other than its own ends, that an arrow runs through. */
function crossed(edge: FlowEdge, nodes: readonly FlowNodeBox[]): number[] {
  return nodes.flatMap((n, i) => {
    if (i === edge.from || i === edge.to) return [];
    const [l, r, t, b] = [n.cx - n.width / 2, n.cx + n.width / 2, n.cy - n.height / 2, n.cy + n.height / 2];
    const hit = edge.path.some((p, k) => {
      const q = edge.path[k + 1];
      return q !== undefined && Math.max(p.x, q.x) > l && Math.min(p.x, q.x) < r && Math.max(p.y, q.y) > t && Math.min(p.y, q.y) < b;
    });
    return hit ? [i] : [];
  });
}

describe('fluxograma na tela deitada', () => {
  const branches = [node(1, 'start'), node(1, 'decision'), node(0), node(2), node(1, 'decision'), node(1, 'end')];
  const edges = [{ from: 0, to: 1 }, { from: 1, to: 2 }, { from: 1, to: 3 }, { from: 2, to: 4 }, { from: 3, to: 4 }, { from: 4, to: 5 }, { from: 4, to: 1 }, { from: 1, to: 4 }];

  test('corre da esquerda para a direita, e os ramos de uma decisão dividem o passo', () => {
    assert.deepEqual(flowSteps(branches, edges), [0, 1, 2, 2, 3, 4]);
    const { nodes } = layoutOf(branches, edges);
    assert.equal(nodes[2].cx, nodes[3].cx);
    assert.ok(nodes[2].cy < nodes[1].cy && nodes[1].cy < nodes[3].cy);
    assert.ok(nodes[0].cx < nodes[1].cx && nodes[1].cx < nodes[2].cx && nodes[3].cx < nodes[4].cx);
    assert.ok(nodes.every((n) => n.cx - n.width / 2 >= 96 && n.cx + n.width / 2 <= 1824 && n.cy + n.height / 2 <= 728));
  });

  test('sem ligação entre si, só a faixa já ocupada abre outro passo', () => {
    assert.deepEqual(flowSteps([node(0), node(1), node(1)], [{ from: 0, to: 2 }]), [0, 0, 1]);
    assert.deepEqual(flowSteps([node(0), node(1), node(2)], [{ from: 0, to: 1 }, { from: 1, to: 2 }]), [0, 1, 2]);
  });

  test('com passos demais, continua numa faixa de baixo com texto do mesmo tamanho', () => {
    const { nodes, edges: drawn } = layoutOf(Array.from({ length: 10 }, () => node()));
    assert.equal(nodes[5].cx, nodes[0].cx);
    assert.ok(nodes[5].cy > nodes[4].cy + nodes[4].height);
    assert.ok(nodes.every((n) => n.width >= 230));
    assert.equal(drawn[4].path.at(-1)!.x, nodes[5].cx - nodes[5].width / 2, 'entra pela esquerda');
  });

  test('nenhuma seta passa por cima de uma forma que não é a dela', () => {
    const three = [node(1, 'decision'), node(0), node(1), node(2), node(1), node(0), node(2)];
    const cases = [
      layoutOf(branches, edges),
      // Every pair of nodes, forwards and backwards, when they are not in the same step.
      ...three.flatMap((_, from) => three.flatMap((__, to) => (from === to ? [] : [layoutOf(three, [{ from: 0, to: 1 }, { from: 0, to: 2 }, { from: 0, to: 3 }, { from: 1, to: 4 }, { from: 2, to: 4 }, { from, to }])]))),
      layoutOf(Array.from({ length: 8 }, (_, i) => node(i % 3)), [{ from: 0, to: 7 }, { from: 7, to: 0 }, { from: 2, to: 5 }]),
    ];
    for (const { nodes, edges: drawn } of cases) for (const edge of drawn) assert.deepEqual(crossed(edge, nodes), [], `${edge.from} → ${edge.to}: ${JSON.stringify(edge.path)}`);
  });

  test('a seta que volta não entra pelo vértice de onde sai um ramo', () => {
    const { edges: drawn } = layoutOf(branches, edges);
    const [no, back] = [drawn[2], drawn[6]];
    assert.notDeepEqual(back.path.at(-1), no.path[0]);
  });

  test('um índice fora da lista é recusado como na vertical', () => {
    const bad = wideFlowLayout([node(), node()], [{ from: 0, to: 4 }], area);
    assert.ok(!bad.ok && /ligação 0 tem to 4/.test(bad.reason));
  });
});

describe('árvore na tela deitada', () => {
  const wide = treeArea({ nodeHeight: 96, levelGap: 70, maxNodeWidth: 320 }, 96, 120, 1728);
  const star = (leaves: number) => [{ label: 'raiz' }, ...Array.from({ length: leaves }, () => ({ label: 'folha', parent: 0 }))];

  test('até sete folhas fica em pé; com mais, deita e as folhas empilham sem se tocar', () => {
    const standing = wideTreeLayout(star(7), wide, 728);
    assert.ok(standing.ok && !standing.lying && new Set(standing.nodes.slice(1).map((n) => n.top)).size === 1);
    const lying = wideTreeLayout(star(10), wide, 728);
    assert.ok(lying.ok && lying.lying);
    const [root, ...leaves] = lying.nodes;
    leaves.forEach((leaf, i) => assert.ok(leaf.left > root.left + root.width && (i === 0 || leaf.top >= leaves[i - 1].top + leaves[i - 1].height + 8)));
    assert.ok(leaves.at(-1)!.top + leaves.at(-1)!.height <= 740);
    const path = lyingEdgePath(root, leaves[0]);
    assert.deepEqual([path[0].x, path.at(-1)!.x], [root.left + root.width, leaves[0].left]);
  });

  test('níveis demais para a largura são recusados, sem caixa espremida', () => {
    const chain = Array.from({ length: 12 }, (_, i) => (i === 0 ? { label: 'n' } : { label: 'n', parent: i - 1 }));
    const layout = wideTreeLayout(chain, wide, 728);
    assert.ok(!layout.ok && /12 níveis/.test(layout.reason));
  });
});

test('tabela deitada: a largura segue o texto de cada coluna e continua fechando na mesma borda', () => {
  const weights = columnWeights(['Nome', 'Ano'], [{ cells: ['Constantinopla', '330'] }]);
  const geometry = tableGeometry(2, 1, { x: 96, y: 100, width: 1728, rowHeight: 88 }, weights);
  assert.ok(geometry.columnWidths[0] > geometry.columnWidths[1] * 1.8);
  assert.equal(Math.round(geometry.columnLefts[1] + geometry.columnWidths[1]), geometry.right);
});
