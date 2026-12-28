import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { cueWordsField } from '../../shared/cue-field.ts';
import type { DiagramFont } from '../draw.ts';
import { fontField, strokeWidthField } from '../fields.ts';

/** Content and style of a tree, shared with the "Lousa dev" template (step kind `tree`). */
export const TREE_FIELDS = {
  nodes: {
    type: 'list',
    required: true,
    min: 2,
    max: 15,
    of: {
      type: 'object',
      fields: {
        label: { type: 'text', required: true, maxChars: 14, maxLines: 1, label: 'Rótulo do nó' },
        parent: {
          type: 'integer',
          required: false,
          min: 0,
          max: 14,
          label: 'Pai (índice)',
          description: 'Índice de um nó ANTERIOR da lista; sem valor, o nó é uma raiz. Um índice inválido é erro de render (o validador não compara campos).',
        },
      },
    },
    label: 'Nós',
    description: 'Em ordem de aparição; cada nó se desenha depois do anterior, ligado ao pai.',
  },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor dos conectores e do texto' },
  nodeColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor da caixa dos nós' },
  strokeWidth: strokeWidthField(4),
  font: fontField('hand'),
  size: { type: 'integer', required: false, default: 36, min: 24, max: 64, label: 'Tamanho do texto' },
  nodeHeight: { type: 'integer', required: false, default: 76, min: 48, max: 160, label: 'Altura do nó' },
  levelGap: { type: 'integer', required: false, default: 90, min: 30, max: 300, label: 'Espaço entre níveis' },
  maxNodeWidth: { type: 'integer', required: false, default: 220, min: 80, max: 500, label: 'Largura máxima do nó' },
  stagger: { type: 'integer', required: false, default: 10, min: 1, max: 120, label: 'Quadros entre um nó e o próximo' },
  edgeFrames: { type: 'integer', required: false, default: 8, min: 1, max: 120, label: 'Quadros do conector' },
  nodeFrames: { type: 'integer', required: false, default: 12, min: 1, max: 120, label: 'Quadros da caixa' },
} satisfies Record<string, PropSchema>;

/**
 * `diagram.tree` v1 (TreeDiagram): a tree whose nodes (boxes with a
 * handwritten label) draw themselves one after another, each connected to its
 * parent by an elbow line. The box and the connector are strokes; layout in
 * tree/layout.ts.
 */
export const treeEntry = defineEntry({
  id: 'diagram.tree',
  version: 1,
  name: 'Árvore',
  description: 'Árvore de nós rotulados que se desenham um a um, ligados ao pai por conectores em cotovelo.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 70, min: 0, max: 1080, label: 'Esquerda (x)' },
    y: { type: 'integer', required: false, default: 560, min: 0, max: 1920, label: 'Topo (y)' },
    treeWidth: { type: 'integer', required: false, default: 880, min: 200, max: 1080, label: 'Largura da árvore' },
    ...TREE_FIELDS,
  },
  formats: { horizontal: { props: {
        x: { default: 96, max: 1920 },
        y: { default: 120, max: 1080 },
        treeWidth: { default: 1728, max: 1920 },
        nodes: { description: 'Em ordem de aparição; cada nó se desenha depois do anterior, ligado ao pai. Com muitas folhas ou mais de 4 níveis, a árvore corre da esquerda para a direita.' },
        size: { default: 44, min: 40 },
        nodeHeight: { default: 96 },
        levelGap: { default: 70 },
        maxNodeWidth: { default: 320 },
      } } },
});

/** `diagram.tree` v2: v1 whose nodes may each open on a word of the narration, in boxes of the color of the brand. */
export const treeEntryV2 = defineEntry({
  ...treeEntry,
  version: 2,
  props: {
    ...treeEntry.props,
    nodeColor: { ...TREE_FIELDS.nodeColor, default: 'accent' },
    cueWords: { ...cueWordsField(15, 'nó'), description: 'Índice da palavra da transcrição em que cada nó começa a se desenhar, um por nó, na ordem de nodes. Um filho não abre antes do pai. Sem valor, o ritmo de stagger.' },
  },
});

export interface TreeContentProps {
  nodes: { label: string; parent?: number }[];
  color: string;
  nodeColor: string;
  strokeWidth: number;
  font: DiagramFont;
  size: number;
  nodeHeight: number;
  levelGap: number;
  maxNodeWidth: number;
  stagger: number;
  edgeFrames: number;
  nodeFrames: number;
}

export interface TreeProps extends TreeContentProps {
  x: number;
  y: number;
  treeWidth: number;
  /** From v2 on. */
  cueWords?: number[];
}
