import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';

export const SPLIT_AXES = ['vertical', 'horizontal'] as const;

/**
 * `layout.split-screen` v1: two layers of the scene side by side (or one over the other) with a crisp
 * divider that may move. Each layer keeps the coordinates of the frame and is cropped to its side, so the
 * same screen in two states lines up.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const splitScreenEntry = defineEntry({
  id: 'layout.split-screen',
  version: 1,
  name: 'Tela dividida',
  description: 'Duas camadas da cena divididas por uma linha nítida que pode andar. Para antes e depois ou duas partes que se encontram.',
  category: 'layout',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 10, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    first: layerRefField('Camada da esquerda ou de cima'),
    second: layerRefField('Camada da direita ou de baixo'),
    axis: { type: 'enum', required: false, default: 'vertical', values: [...SPLIT_AXES], label: 'Linha', description: '`vertical` separa esquerda e direita; `horizontal`, cima e baixo.' },
    from: { type: 'number', required: false, default: 0.5, min: 0, max: 1, label: 'Posição inicial da divisa', description: 'Fração do quadro que fica com a primeira camada.' },
    to: { type: 'number', required: false, default: 0.5, min: 0, max: 1, label: 'Posição final da divisa' },
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 5390, label: 'Quadro em que a divisa anda' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'A divisa anda nesta palavra da transcrição, no lugar de startAt.' },
    frames: { type: 'integer', required: false, default: 16, min: 4, max: 60, label: 'Quadros do movimento' },
    dividerWidth: { type: 'integer', required: false, default: 6, min: 0, max: 24, label: 'Espessura da divisa (px)', description: '0 tira a linha.' },
    dividerColor: { type: 'color', required: false, label: 'Cor da divisa', description: 'Sem valor, a cor de linha da marca.' },
    joinAt: { type: 'integer', required: false, min: 0, max: 5390, label: 'Quadro em que a divisa some', description: 'A linha encolhe para o meio em `frames` quadros e as duas partes ficam juntas.' },
  },
  formats: {
    horizontal: {
      durationRule: { kind: 'range', minFrames: 10, maxFrames: 36_000 },
      props: { startAt: { max: 35_990 }, joinAt: { max: 35_990 } },
    },
  },
});

export interface SplitScreenProps {
  first: string;
  second: string;
  axis: (typeof SPLIT_AXES)[number];
  from: number;
  to: number;
  startAt: number;
  cueWord?: number;
  frames: number;
  dividerWidth: number;
  dividerColor?: string;
  joinAt?: number;
}
