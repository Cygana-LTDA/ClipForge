import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.char-scramble` v1: letters that keep changing until each one settles on the answer (Cygana,
 * "a adivinhação que acaba"). Every letter has the fixed box of its final glyph, so nothing shifts.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const charScrambleEntry = defineEntry({
  id: 'text.char-scramble',
  version: 1,
  name: 'Letras que assentam',
  description: 'Letras embaralhadas que assentam uma a uma na frase final. Use uma vez por vídeo.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 600 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    lines: { type: 'list', required: true, min: 1, max: 3, of: { type: 'text', maxChars: 14, maxLines: 1 }, label: 'Linhas' },
    settleAt: { type: 'integer', required: false, default: 0, min: 0, max: 300, label: 'Quadro em que a primeira letra assenta', description: 'Antes disso, tudo fica embaralhado: é o tempo da dúvida.' },
    settleEvery: { type: 'integer', required: false, default: 2, min: 1, max: 6, label: 'Quadros por letra' },
    changeEvery: { type: 'integer', required: false, default: 3, min: 2, max: 10, label: 'Quadros por troca', description: 'Quantos quadros cada letra embaralhada fica na tela.' },
    y: { type: 'integer', required: false, default: 760, min: 300, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 140, min: 66, max: 200, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor da frase' },
    scrambleColor: { type: 'color', required: false, default: 'muted', label: 'Cor das letras embaralhadas' },
  },
});

export interface CharScrambleProps {
  lines: string[];
  settleAt: number;
  settleEvery: number;
  changeEvery: number;
  y: number;
  size: number;
  align: ColumnAlign;
  textColor: string;
  scrambleColor: string;
}
