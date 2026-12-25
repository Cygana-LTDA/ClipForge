import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../draw.ts';
import { fontField, strokeWidthField } from '../fields.ts';
import { FLOW_SHAPES, type FlowShape } from './layout.ts';

/** Content and style of a flowchart, shared with the "Lousa dev" template (step kind `flowchart`). */
export const FLOWCHART_FIELDS = {
  nodes: {
    type: 'list',
    required: true,
    min: 2,
    max: 10,
    of: {
      type: 'object',
      fields: {
        label: { type: 'text', required: true, maxChars: 16, maxLines: 1, label: 'Texto do nó' },
        shape: { type: 'enum', required: false, default: 'process', values: [...FLOW_SHAPES], label: 'Forma' },
        col: { type: 'integer', required: false, default: 1, min: 0, max: 2, label: 'Coluna (0 esquerda, 1 centro, 2 direita)' },
      },
    },
    label: 'Nós',
    description: 'Um por linha, de cima para baixo, na ordem da lista. A coluna coloca ramos de decisão ao lado.',
  },
  edges: {
    type: 'list',
    required: false,
    min: 1,
    max: 14,
    of: {
      type: 'object',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 9, label: 'Nó de origem (índice)' },
        to: { type: 'integer', required: true, min: 0, max: 9, label: 'Nó de destino (índice)' },
        label: { type: 'text', required: false, maxChars: 6, maxLines: 1, label: 'Rótulo (Sim, Não…)' },
      },
    },
    label: 'Ligações',
    description: 'Sem a lista, cada nó liga ao seguinte. Ligação para trás ou que pula nós contorna pela direita. Um índice fora da lista é erro de render.',
  },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor das ligações e do texto' },
  nodeColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor das formas' },
  labelColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor dos rótulos das ligações' },
  strokeWidth: strokeWidthField(4),
  font: fontField('hand'),
  size: { type: 'integer', required: false, default: 34, min: 24, max: 56, label: 'Tamanho do texto' },
  rowPitch: { type: 'integer', required: false, default: 150, min: 90, max: 300, label: 'Distância entre linhas' },
  nodeHeight: { type: 'integer', required: false, default: 84, min: 56, max: 140, label: 'Altura do nó' },
  nodeFrames: { type: 'integer', required: false, default: 12, min: 1, max: 120, label: 'Quadros da forma' },
  edgeFrames: { type: 'integer', required: false, default: 10, min: 1, max: 120, label: 'Quadros da ligação' },
} satisfies Record<string, PropSchema>;

/**
 * `diagram.flowchart` v1: a vertical flowchart (start/end pills, process
 * boxes, decision diamonds) that draws itself node by node with arrows
 * between them; side columns carry the branches of a decision and a lane on
 * the right carries loops back. Layout and routing in flowchart/layout.ts.
 */
export const flowchartEntry = defineEntry({
  id: 'diagram.flowchart',
  version: 1,
  name: 'Fluxograma',
  description: 'Fluxograma vertical com início/fim, processos e decisões que se desenha nó a nó, com setas e rótulos Sim/Não.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 70, min: 0, max: 1080, label: 'Esquerda (x)' },
    y: { type: 'integer', required: false, default: 540, min: 0, max: 1920, label: 'Topo (y)' },
    flowWidth: { type: 'integer', required: false, default: 880, min: 400, max: 1080, label: 'Largura da área' },
    ...FLOWCHART_FIELDS,
  },
  formats: { horizontal: { props: {
        x: { default: 96, max: 1920 },
        y: { default: 104, max: 1080 },
        flowWidth: { default: 1728, min: 700, max: 1920 },
        nodes: {
          description: 'Da esquerda para a direita, na ordem da lista. Nós em faixas diferentes e sem ligação entre si dividem o mesmo passo.',
          of: { fields: { label: { maxChars: 22, description: 'Em até duas linhas.' }, col: { description: 'Na tela deitada é a faixa: 0 em cima, 1 no meio, 2 embaixo.' } } },
        },
        edges: { description: 'Sem a lista, cada nó liga ao seguinte. Ligação para trás contorna por baixo ou por cima. Um índice fora da lista é erro de render.' },
        size: { default: 44, min: 40 },
        rowPitch: { default: 190, description: 'Entre os centros de duas faixas.' },
        nodeHeight: { default: 110 },
      } } },
});

export interface FlowchartContentProps {
  nodes: { label: string; shape: FlowShape; col: number }[];
  edges?: { from: number; to: number; label?: string }[];
  color: string;
  nodeColor: string;
  labelColor: string;
  strokeWidth: number;
  font: DiagramFont;
  size: number;
  rowPitch: number;
  nodeHeight: number;
  nodeFrames: number;
  edgeFrames: number;
}

export interface FlowchartProps extends FlowchartContentProps {
  x: number;
  y: number;
  flowWidth: number;
}
