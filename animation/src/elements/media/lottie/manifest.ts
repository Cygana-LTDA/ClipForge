import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { FIT_VALUES, MEDIA_RECT_FIELDS, MEDIA_RECT_HORIZONTAL, type MediaFit, type MediaRectProps } from '../shared.ts';

/**
 * `media.lottie` v1 (LottieLayer): a project asset of kind `lottie` (After Effects/Bodymovin JSON accepted by
 * validate/lottie.ts) played inside a box, one frame of the animation per frame of the video.
 */
export const lottieEntry = defineEntry({
  id: 'media.lottie',
  version: 1,
  name: 'Lottie',
  description: 'Animação Lottie do projeto numa caixa (tela cheia por padrão), com ajuste contain/cover, velocidade, início e repetição.',
  category: 'media',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: true because the box has no background: only what the animation draws covers the video in overlay mode.
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['lottie'], label: 'Animação Lottie' },
    ...MEDIA_RECT_FIELDS,
    fit: { type: 'enum', required: false, default: 'contain', values: [...FIT_VALUES], label: 'Ajuste', description: 'contain mostra a animação inteira, centralizada; cover enche a caixa cortando o excesso.' },
    speed: { type: 'number', required: false, default: 1, min: 0.1, max: 10, label: 'Velocidade', description: '1 é o tempo real do arquivo, seja qual for a taxa de quadros dele.' },
    startSeconds: { type: 'number', required: false, default: 0, min: 0, max: 600, label: 'Início na animação (s)' },
    loop: { type: 'boolean', required: false, default: false, label: 'Repetir', description: 'Desligado, o último quadro fica na tela.' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: MEDIA_RECT_HORIZONTAL,
    },
  },
});

export interface LottieProps extends MediaRectProps {
  asset: string;
  fit: MediaFit;
  speed: number;
  startSeconds: number;
  loop: boolean;
}
