import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.kinetic-word-stack` v1: one word per line, each entering with the brand's gesture, in the
 * brand's order. Short sentences of a hook, a turn or an ending.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const kineticWordStackEntry = defineEntry({
  id: 'text.kinetic-word-stack',
  version: 1,
  name: 'Pilha de palavras',
  description: 'Uma palavra por linha, grande, cada uma entrando com o gesto da marca. Para gancho, virada ou fecho.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 20, maxFrames: 600 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    words: { type: 'list', required: true, min: 2, max: 5, of: { type: 'text', maxChars: 14, maxLines: 1 }, label: 'Palavras' },
    cueWords: cueWordsField(5, 'palavra'),
    emphasis: { type: 'integer', required: false, min: 0, max: 4, label: 'Palavra em destaque', description: 'Posição na lista, a partir de 0. Uma por frase.' },
    y: { type: 'integer', required: false, default: 760, min: 300, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 168, min: 66, max: 200, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'center', values: ALIGN_VALUES, label: 'Alinhamento' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
    emphasisColor: { type: 'color', required: false, label: 'Cor do destaque', description: 'Sem valor, a cor de destaque da marca.' },
    exit: { type: 'boolean', required: false, default: false, label: 'Sai com o gesto no fim da camada' },
  },
  formats: {
    horizontal: {
      props: {
        y: { default: 400, min: 120, max: 960 },
        size: { default: 176, max: 260 },
      },
    },
  },
});

/** `text.kinetic-word-stack` v2: v1 with `x`, and an entrance that never passes the margin of the screen. */
export const kineticWordStackEntryV2 = defineEntry({
  ...kineticWordStackEntry,
  version: 2,
  props: {
    ...kineticWordStackEntry.props,
    x: { type: 'integer', required: false, min: 70, max: 880, label: 'Lugar horizontal (px)', description: 'center: o meio das palavras. left: a borda esquerda delas. Sem valor, o meio da tela ou o começo da coluna. Com left, o gesto da marca encurta para caber entre a margem e o x: afaste o x da margem para ele andar mais.' },
  },
  formats: { horizontal: { props: { ...kineticWordStackEntry.formats!.horizontal!.props, x: { min: 140, max: 1720 } } } },
});

export interface KineticWordStackProps {
  words: string[];
  cueWords?: number[];
  emphasis?: number;
  y: number;
  size: number;
  align: ColumnAlign;
  textColor: string;
  emphasisColor?: string;
  exit: boolean;
  /** From v2 on. */
  x?: number;
}
