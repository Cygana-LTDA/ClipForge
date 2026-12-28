import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { MEDIA_LOOK_FIELDS, MEDIA_LOOK_FIELDS_V2, MEDIA_LOOK_HORIZONTAL, MEDIA_RECT_FIELDS, MEDIA_RECT_HORIZONTAL, type MediaLookProps, type MediaRectProps } from '../shared.ts';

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
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['image'], label: 'Imagem' },
    ...MEDIA_RECT_FIELDS,
    ...MEDIA_LOOK_FIELDS,
    fadeFrames: { type: 'integer', required: false, default: 0, min: 0, max: 60, label: 'Quadros do fade de entrada' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { ...MEDIA_RECT_HORIZONTAL, ...MEDIA_LOOK_HORIZONTAL },
    },
  },
});

/** `media.image` v2: v1 with nothing behind the picture, so a transparent PNG shows what is under it. With `background`, the pixels of v1. */
export const imageEntryV2 = defineEntry({
  ...imageEntry,
  version: 2,
  description: 'Imagem do projeto numa caixa (tela cheia por padrão), com ajuste cover/contain, foco, escurecimento e fade de entrada. PNG transparente mostra o que está atrás.',
  props: { ...imageEntry.props, ...MEDIA_LOOK_FIELDS_V2 },
});

export interface ImageProps extends MediaRectProps, MediaLookProps {
  asset: string;
  fadeFrames: number;
}
