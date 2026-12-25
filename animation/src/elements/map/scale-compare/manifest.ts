import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { boxProps, COUNTRY_CODE, horizontalBox, STAGE_BOX, STAGE_BOX_HORIZONTAL, type MapBoxProps } from '../shared-props.ts';

/**
 * `data.scale-compare` v1 (docs/index.html#animacao-catalogo, ScaleCompare): 2–5
 * countries at the same scale (each in an equal-area projection centered on
 * itself), side by side from the smallest to the largest; the camera starts
 * on the smallest and pulls back until all fit. Sizes come from the atlas
 * geometry (Natural Earth 110m); a number shown in a label must come from a
 * sourced data series (see the maps.compare template), never be typed here.
 */
export const scaleCompareEntry = defineEntry({
  id: 'data.scale-compare',
  version: 1,
  name: 'Comparação de tamanho',
  description: 'Países na mesma escala (área real), do menor para o maior, com a câmera começando no menor e se afastando até mostrar todos.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    items: {
      type: 'list',
      required: true,
      min: 2,
      max: 5,
      label: 'Países',
      of: {
        type: 'object',
        fields: {
          code: { ...COUNTRY_CODE, required: true, label: 'País (ISO alpha-2)' },
          label: { type: 'text', required: false, maxChars: 18, maxLines: 1, label: 'Rótulo' },
          color: { type: 'color', required: false, default: 'accent', label: 'Cor' },
        },
      },
    },
    holdFrames: { type: 'integer', required: false, default: 20, min: 0, max: 600, label: 'Quadros no menor antes de afastar' },
    pullFrames: { type: 'integer', required: false, default: 60, min: 1, max: 1800, label: 'Quadros do afastamento' },
    startFraction: { type: 'number', required: false, default: 0.55, min: 0.1, max: 1, label: 'Tamanho do menor no início (fração da caixa)' },
    ...boxProps(STAGE_BOX),
  },
  formats: {
    horizontal: {
      props: horizontalBox(STAGE_BOX_HORIZONTAL),
    },
  },
});

export interface ScaleCompareItem {
  code: string;
  label?: string;
  color: string;
}

export interface ScaleCompareProps extends MapBoxProps {
  items: ScaleCompareItem[];
  holdFrames: number;
  pullFrames: number;
  startFraction: number;
}
