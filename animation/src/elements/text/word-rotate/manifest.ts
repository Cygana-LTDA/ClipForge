import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.word-rotate` v1: a fixed sentence whose last word changes in place, like a panel that turns.
 * The first word is there from frame 0 (hook). The swap (frames and px) is the brand's.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const wordRotateEntry = defineEntry({
  id: 'text.word-rotate',
  version: 1,
  name: 'Palavra que troca',
  description: 'Frase fixa com uma palavra que troca no mesmo lugar, como um painel que vira. A troca segue a marca do documento.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    prefix: { type: 'text', required: true, maxChars: 48, maxLines: 2, label: 'Parte fixa' },
    words: { type: 'list', required: true, min: 2, max: 6, of: { type: 'text', maxChars: 16, maxLines: 1 }, label: 'Palavras' },
    hold: { type: 'integer', required: false, default: 30, min: 15, max: 120, label: 'Quadros por palavra' },
    cueWords: cueWordsField(6, 'palavra'),
    y: { type: 'integer', required: false, default: 700, min: 260, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 120, min: 52, max: 200, label: 'Tamanho máximo (px)', description: 'Diminui sozinho até a palavra mais longa caber.' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor da frase' },
    wordColor: { type: 'color', required: false, label: 'Cor da palavra', description: 'Sem valor, a cor de destaque da marca.' },
  },
  formats: {
    horizontal: {
      props: {
        y: { default: 400, min: 120, max: 960 },
        size: { default: 128, max: 240 },
      },
    },
  },
});

export interface WordRotateProps {
  prefix: string;
  words: string[];
  hold: number;
  cueWords?: number[];
  y: number;
  size: number;
  align: ColumnAlign;
  textColor: string;
  wordColor?: string;
}
