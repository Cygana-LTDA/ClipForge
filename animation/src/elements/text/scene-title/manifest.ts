import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.scene-title` v1: the title of a scene, readable from frame 0, and the word that matters in the
 * shape of the brand's craft (`keyword` of the surface): a key, a slanted cut, a cable tag, a pill or
 * just the accent color. The word is the last piece: it enters with the gesture.
 */
export const sceneTitleEntry = defineEntry({
  id: 'text.scene-title',
  version: 1,
  name: 'Título da cena',
  description: 'Título de uma a três linhas, com a palavra-chave destacada do jeito da marca: tecla, corte inclinado, etiqueta de cabo, pílula ou só a cor.',
  category: 'text',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    text: { type: 'richText', required: true, maxChars: 72, maxLines: 3, maxKeywords: 1, label: 'Título', description: 'Marque a palavra-chave com [[ ]]. A quebra de linha é automática.' },
    keywordAt: { type: 'integer', required: false, default: 0, min: 0, max: 600, label: 'Quadro em que a palavra-chave entra', description: '0: já está na tela. O lugar dela fica guardado.' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'A palavra-chave entra nesta palavra da transcrição, no lugar de keywordAt.' },
    top: { type: 'integer', required: false, default: 220, min: 200, max: 1200, label: 'Topo (px)' },
    size: { type: 'integer', required: false, default: 112, min: 52, max: 160, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
  },
});

export interface SceneTitleProps {
  text: string;
  keywordAt: number;
  cueWord?: number;
  top: number;
  size: number;
  align: ColumnAlign;
}
