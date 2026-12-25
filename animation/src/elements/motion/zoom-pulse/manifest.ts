import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';

/**
 * `motion.zoom-pulse` v1: another layer grows a little and comes back, once per beat (Shiva Labs: the
 * blow on the point of the defect). Never a shake, never a blur.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const zoomPulseEntry = defineEntry({
  id: 'motion.zoom-pulse',
  version: 1,
  name: 'Pulso de zoom',
  description: 'Outra camada da cena cresce um pouco e volta, num golpe curto a partir de um ponto. Para marcar um momento, não para enfeitar.',
  category: 'motion',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 6, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    content: layerRefField('Camada que pulsa'),
    at: { type: 'list', required: false, min: 0, max: 6, of: { type: 'integer', min: 0, max: 5394 }, label: 'Quadros do pulso', description: 'Sem valor (nem cueWords), um pulso no quadro 0.' },
    cueWords: { type: 'list', required: false, min: 0, max: 6, of: { type: 'integer', min: 0, max: 99999 }, label: 'Palavras da narração (índices)', description: 'Um pulso em cada palavra da transcrição, no lugar de at.' },
    peak: { type: 'number', required: false, default: 1.08, min: 1.02, max: 1.2, label: 'Escala no auge' },
    frames: { type: 'integer', required: false, default: 8, min: 4, max: 24, label: 'Quadros do pulso, ida e volta' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Ponto x (px)' },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920, label: 'Ponto y (px)' },
  },
  formats: {
    horizontal: {
      durationRule: { kind: 'range', minFrames: 6, maxFrames: 36_000 },
      props: { at: { of: { max: 35_994 } }, x: { default: 960, max: 1920 }, y: { default: 540, max: 1080 } },
    },
  },
});

export interface ZoomPulseProps {
  content: string;
  at?: number[];
  cueWords?: number[];
  peak: number;
  frames: number;
  x: number;
  y: number;
}
