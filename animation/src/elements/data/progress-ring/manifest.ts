import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';

export const RING_SHAPES = ['ring', 'arcs'] as const;

/**
 * `data.progress-ring` v1: a ring that advances one step per item checked, never continuously, with the
 * item written under it and the count in the middle. The only number on screen is how many of the listed
 * items are done, so there is no series to cite.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const progressRingEntry = defineEntry({
  id: 'data.progress-ring',
  version: 1,
  name: 'Anel de progresso por item',
  description: 'Anel que avança um passo a cada item conferido, com o item atual embaixo e a conta no meio. Mostra o andamento de uma lista, não uma porcentagem.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 1800 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    items: { type: 'list', required: true, min: 2, max: 8, of: { type: 'text', maxChars: 32, maxLines: 2 }, label: 'Itens' },
    startAt: { type: 'integer', required: false, default: 12, min: 0, max: 900, label: 'Quadro do primeiro item' },
    hold: { type: 'integer', required: false, default: 30, min: 4, max: 180, label: 'Quadros por item' },
    cueWords: cueWordsField(8, 'item'),
    shape: { type: 'enum', required: false, default: 'ring', values: [...RING_SHAPES], label: 'Forma', description: '`arcs` separa um arco por item.' },
    x: { type: 'integer', required: false, default: 540, min: 280, max: 800, label: 'Centro x (px)' },
    y: { type: 'integer', required: false, default: 700, min: 420, max: 1100, label: 'Centro y (px)' },
    radius: { type: 'integer', required: false, default: 210, min: 120, max: 300, label: 'Raio (px)' },
    strokeWidth: { type: 'integer', required: false, default: 12, min: 6, max: 40, label: 'Espessura (px)' },
    color: { type: 'color', required: false, label: 'Cor do avanço', description: 'Sem valor, a cor de linha da marca.' },
    trackColor: { type: 'color', required: false, label: 'Cor do trilho', description: 'Sem valor, a cor inativa da superfície.' },
  },
  formats: {
    horizontal: {
      props: {
        x: { default: 620, min: 340, max: 1580, description: 'A lista dos itens fica do lado com mais espaço.' },
        y: { default: 390, min: 340, max: 760 },
        radius: { default: 230 },
        strokeWidth: { default: 20 },
      },
    },
  },
});

export interface ProgressRingProps {
  items: string[];
  startAt: number;
  hold: number;
  cueWords?: number[];
  shape: (typeof RING_SHAPES)[number];
  x: number;
  y: number;
  radius: number;
  strokeWidth: number;
  color?: string;
  trackColor?: string;
}
