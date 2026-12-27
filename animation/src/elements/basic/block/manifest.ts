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

export interface BlockProps {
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
