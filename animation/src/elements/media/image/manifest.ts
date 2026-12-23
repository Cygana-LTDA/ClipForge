import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { MEDIA_LOOK_FIELDS, MEDIA_RECT_FIELDS, type MediaLookProps, type MediaRectProps } from '../shared.ts';

/**
 * `media.image` v1 (ImageLayer): a project image in a box (the whole frame by
 * default), `cover` or `contain`, optionally darkened and faded in. The asset
 * is referenced by id; there is no URL and no file path in the document.
 */
export const imageEntry = defineEntry({
  id: 'media.image',
  version: 1,
  name: 'Imagem',
  description: 'Imagem do projeto numa caixa (tela cheia por padrão), com ajuste cover/contain, foco, escurecimento e fade de entrada.',
  category: 'media',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['image'], label: 'Imagem' },
    ...MEDIA_RECT_FIELDS,
    ...MEDIA_LOOK_FIELDS,
    fadeFrames: { type: 'integer', required: false, default: 0, min: 0, max: 60, label: 'Quadros do fade de entrada' },
  },
});

export interface ImageProps extends MediaRectProps, MediaLookProps {
  asset: string;
  fadeFrames: number;
}
