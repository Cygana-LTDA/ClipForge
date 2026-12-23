import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { KEN_BURNS_FIELDS, MEDIA_LOOK_FIELDS, MEDIA_RECT_FIELDS, type KenBurnsFieldProps, type MediaLookProps, type MediaRectProps } from '../shared.ts';

/**
 * `media.ken-burns` v1 (KenBurns): zoom and pan over an image for the whole
 * layer. Progress is the layer frame over its length, so the move always ends
 * with the layer; the focus is clamped so the box never shows the background.
 * It is a pure function of the frame (docs/index.html#animacao-pacote).
 */
export const kenBurnsEntry = defineEntry({
  id: 'media.ken-burns',
  version: 1,
  name: 'Ken Burns',
  description: 'Zoom e pan lentos sobre uma imagem do projeto, do primeiro ao último quadro da camada.',
  category: 'media',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 2, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['image'], label: 'Imagem' },
    ...MEDIA_RECT_FIELDS,
    ...MEDIA_LOOK_FIELDS,
    ...KEN_BURNS_FIELDS,
  },
});

export interface KenBurnsProps extends MediaRectProps, MediaLookProps, KenBurnsFieldProps {
  asset: string;
}
