import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `label.leader-line` v1: a dot on the point being labeled, a 3 px guide line
 * that draws itself from the dot to the label point, then a short uppercase
 * spaced label beyond that point. The text sits on the far side of the line:
 * to the right when the label point is right of the anchor, to the left when
 * it is left, and centered above/below when the line is vertical.
 */
export const leaderLineEntry = defineEntry({
  id: 'label.leader-line',
  version: 1,
  name: 'Rótulo com linha-guia',
  description: 'Rótulo curto em caixa alta espaçada ligado por uma linha-guia a um ponto da imagem.',
  category: 'label',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own box, never a full-frame background, so it may go over video in the overlay mode (F5).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 24, maxLines: 1, label: 'Texto', description: 'Mostrado em caixa alta.' },
    anchorX: { type: 'integer', required: true, min: 0, max: 1080, label: 'Ponto rotulado (x)' },
    anchorY: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponto rotulado (y)' },
    labelX: { type: 'integer', required: true, min: 0, max: 1080, label: 'Fim da linha (x)' },
    labelY: { type: 'integer', required: true, min: 0, max: 1920, label: 'Fim da linha (y)' },
    size: { type: 'integer', required: false, default: 28, min: 24, max: 56, label: 'Tamanho do texto' },
    color: { type: 'color', required: false, default: 'fg', label: 'Cor da linha e do ponto' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
    drawFrames: { type: 'integer', required: false, default: 10, min: 0, max: 60, label: 'Quadros para desenhar a linha' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        anchorX: { max: 1920 },
        anchorY: { max: 1080 },
        labelX: { max: 1920 },
        labelY: { max: 1080 },
        size: { default: 40, min: 40, max: 72 },
      },
    },
  },
});

export interface LeaderLineProps {
  text: string;
  anchorX: number;
  anchorY: number;
  labelX: number;
  labelY: number;
  size: number;
  color: string;
  textColor: string;
  drawFrames: number;
}
