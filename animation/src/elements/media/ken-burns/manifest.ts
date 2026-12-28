import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { KEN_BURNS_FIELDS, KEN_BURNS_FIELDS_V2, KEN_BURNS_LOOK_HORIZONTAL, MEDIA_LOOK_FIELDS, MEDIA_LOOK_FIELDS_V2, MEDIA_RECT_FIELDS, MEDIA_RECT_HORIZONTAL, type KenBurnsFieldProps, type KenBurnsFit, type MediaLookProps, type MediaRectProps } from '../shared.ts';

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
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['image'], label: 'Imagem' },
    ...MEDIA_RECT_FIELDS,
    ...MEDIA_LOOK_FIELDS,
    ...KEN_BURNS_FIELDS,
  },
  formats: {
    horizontal: {
      durationRule: { kind: 'range', minFrames: 2, maxFrames: 36_000 },
      props: { ...MEDIA_RECT_HORIZONTAL, ...KEN_BURNS_LOOK_HORIZONTAL },
    },
  },
});

/** `media.ken-burns` v2: the camera goes from edge to edge of the picture at any zoom, and nothing is painted behind it unless asked. */
export const kenBurnsEntryV2 = defineEntry({
  ...kenBurnsEntry,
  version: 2,
  description: 'Câmera lenta sobre uma imagem do projeto: aproxima, afasta ou desliza de uma borda à outra, do primeiro ao último quadro da camada.',
  props: {
    ...kenBurnsEntry.props,
    ...MEDIA_LOOK_FIELDS_V2,
    ...KEN_BURNS_FIELDS_V2,
    focusX: { ...MEDIA_LOOK_FIELDS_V2.focusX, description: 'Onde a câmera fica quando fromX e toX não dizem outra coisa. 0 na borda esquerda, 100 na direita.' },
    focusY: { ...MEDIA_LOOK_FIELDS_V2.focusY, description: 'Onde a câmera fica quando fromY e toY não dizem outra coisa. 0 no topo, 100 na base.' },
  },
});

export interface KenBurnsPropsV2 extends Omit<KenBurnsProps, 'fromX' | 'fromY' | 'toX' | 'toY'> {
  fromX?: number;
  fromY?: number;
  toX?: number;
  toY?: number;
}

export interface KenBurnsProps extends MediaRectProps, Omit<MediaLookProps, 'fit'>, KenBurnsFieldProps {
  asset: string;
  fit: KenBurnsFit;
}
