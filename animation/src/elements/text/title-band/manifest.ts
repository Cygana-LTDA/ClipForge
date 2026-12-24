import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `text.title-band` v1 (TitleBand): the dark band across the top (~12% of the
 * height) with uppercase yellow text, as in the pt-BR curiosity references
 * (docs/index.html#animacao-catalogo, template 5). The band slides down and fades in
 * over `enterFrames`; with 0 it is there from the first frame.
 */
export const titleBandEntry = defineEntry({
  id: 'text.title-band',
  version: 1,
  name: 'Faixa de título',
  description: 'Faixa escura no topo com texto amarelo em caixa alta (~12% da altura), para o título da curiosidade.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 48, maxLines: 2, label: 'Texto', description: 'Mostrado em caixa alta.' },
    y: { type: 'integer', required: false, default: 230, min: 120, max: 800, label: 'Centro vertical da faixa (px)', description: '230 é ~12% da altura, como nas referências.' },
    height: { type: 'integer', required: false, default: 190, min: 100, max: 420, label: 'Altura da faixa (px)' },
    background: { type: 'color', required: false, default: '#000000', label: 'Cor da faixa' },
    opacity: { type: 'integer', required: false, default: 100, min: 50, max: 100, label: 'Opacidade da faixa (%)' },
    textColor: { type: 'color', required: false, default: '#FFD60A', label: 'Cor do texto' },
    enterFrames: { type: 'integer', required: false, default: 8, min: 0, max: 30, label: 'Quadros da entrada' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        y: { default: 126, min: 100, max: 980, description: 'Em 126, a faixa começa no topo da área de texto.' },
        height: { default: 140, max: 320 },
      },
    },
  },
});

/** `text.title-band` v2: v1 with the color of the text always declared by the document. Same drawing. */
export const titleBandEntryV2 = defineEntry({
  ...titleBandEntry,
  version: 2,
  description: 'Faixa escura no topo com texto em caixa alta (~12% da altura), na cor que o documento declara.',
  props: { ...titleBandEntry.props, textColor: { type: 'color', required: true, label: 'Cor do texto', description: 'Sobre a faixa escura, accentHi é o destaque da marca e fg o neutro.' } },
});

export interface TitleBandProps {
  text: string;
  y: number;
  height: number;
  background: string;
  opacity: number;
  textColor: string;
  enterFrames: number;
}
