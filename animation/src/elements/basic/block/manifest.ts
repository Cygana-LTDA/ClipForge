import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `basic.block` v1: a solid rectangle that enters with the gesture of the document's brand. It is the
 * full red block of Pixel's current step and the gray rectangle of the acceptance test of the gestures
 * (docs/planos/identidade-animacao-lotus.md, "Teste de aceite").
 *
 * A published version is immutable (references/new-template.md, "Versões"). The gesture itself is brand
 * code: a change there moves every piece that uses it.
 */
export const blockEntry = defineEntry({
  id: 'basic.block',
  version: 1,
  name: 'Bloco com o gesto da marca',
  description: 'Retângulo cheio que entra (e, se pedido, sai) com o gesto da marca do documento. Vários blocos da mesma cena dividem a ordem de entrada por índice e total.',
  category: 'background',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: true, min: 0, max: 1080, label: 'Esquerda (px)' },
    y: { type: 'integer', required: true, min: 0, max: 1920, label: 'Topo (px)' },
    width: { type: 'integer', required: true, min: 8, max: 1080, label: 'Largura (px)' },
    height: { type: 'integer', required: true, min: 8, max: 1920, label: 'Altura (px)' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor' },
    radius: { type: 'integer', required: false, min: 0, max: 200, label: 'Canto (px)', description: 'Sem valor, o canto dos cards da marca.' },
    index: { type: 'integer', required: false, default: 0, min: 0, max: 11, label: 'Posição no grupo' },
    count: { type: 'integer', required: false, default: 1, min: 1, max: 12, label: 'Blocos no grupo' },
    exit: { type: 'boolean', required: false, default: false, label: 'Sai com o gesto no fim da camada' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { x: { max: 1920 }, y: { max: 1080 }, width: { max: 1920 }, height: { max: 1080 } },
    },
  },
});

export const CORNER_VALUES = ['all', 'top', 'bottom', 'left', 'right', 'none'] as const;
export type BlockCorners = (typeof CORNER_VALUES)[number];

/**
 * `basic.block` v2: v1 that may stand still, that joins another block with no seam, and whose radial gesture (Lotus)
 * comes from the side where the block is in its group instead of from its order.
 */
export const blockEntryV2 = defineEntry({
  ...blockEntry,
  version: 2,
  name: 'Bloco',
  description: 'Retângulo cheio, parado ou com o gesto da marca do documento na entrada (e, se pedido, na saída). Vários blocos da mesma cena dividem a ordem de entrada por índice e total.',
  props: {
    ...blockEntry.props,
    still: { type: 'boolean', required: false, default: false, label: 'Parado', description: 'Já está no lugar no primeiro quadro da camada e não se move.' },
    corners: { type: 'enum', required: false, default: 'all', values: [...CORNER_VALUES], label: 'Cantos arredondados', description: 'De que lado ficam os cantos de radius. Para encostar dois blocos sem emenda, deixe retos os cantos do lado que encosta e dê aos dois o mesmo index e count.' },
  },
});

export interface BlockProps {
  /** From v2 on. */
  still?: boolean;
  corners?: BlockCorners;

  x: number;
  y: number;
  width: number;
  height: number;
  color: string;
  radius?: number;
  index: number;
  count: number;
  exit: boolean;
}
