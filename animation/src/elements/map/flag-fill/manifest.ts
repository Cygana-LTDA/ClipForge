import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { boxProps, colorProp, countryProp, horizontalBox, projectionProp, STAGE_BOX, STAGE_BOX_HORIZONTAL, type MapBoxProps, type ProjectionKind } from '../shared-props.ts';

export const FLAG_FILL_REVEALS = ['wipe', 'fade', 'none'] as const;
export type FlagFillReveal = (typeof FLAG_FILL_REVEALS)[number];

/**
 * `map.flag-fill` v1 (docs/index.html#animacao-catalogo, FlagFill): the shape of one
 * country filled with its flag (clip-path), fitted to the box on its mainland.
 * The flag covers the country's bounding box (`slice`), so its stripes keep
 * their proportions. `wipe` uncovers the flag left to right over the empty
 * silhouette, `fade` fades it in.
 */
export const mapFlagFillEntry = defineEntry({
  id: 'map.flag-fill',
  version: 1,
  name: 'País preenchido com a bandeira',
  description: 'Silhueta de um país (código ISO) preenchida com a bandeira, com entrada em wipe ou fade e contorno.',
  category: 'map',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    code: countryProp('País (ISO alpha-2)', true),
    projection: projectionProp('azimuthal-equal-area'),
    ...boxProps(STAGE_BOX),
    reveal: { type: 'enum', required: false, default: 'wipe', values: [...FLAG_FILL_REVEALS], label: 'Entrada' },
    startFrame: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de início da entrada' },
    revealFrames: { type: 'integer', required: false, default: 20, min: 1, max: 300, label: 'Quadros da entrada' },
    silhouetteColor: colorProp('#2E2E2E', 'Cor da silhueta antes da bandeira'),
    outlineColor: colorProp('fg', 'Cor do contorno'),
    outlineWidth: { type: 'integer', required: false, default: 4, min: 0, max: 16, label: 'Contorno (px; 0 = sem; mínimo 3)' },
  },
  formats: {
    horizontal: {
      props: horizontalBox(STAGE_BOX_HORIZONTAL),
    },
  },
});

export interface FlagFillProps extends MapBoxProps {
  code: string;
  projection: ProjectionKind;
  reveal: FlagFillReveal;
  startFrame: number;
  revealFrames: number;
  silhouetteColor: string;
  outlineColor: string;
  outlineWidth: number;
}
