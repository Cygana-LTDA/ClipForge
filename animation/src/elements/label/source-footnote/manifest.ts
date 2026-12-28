import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `label.source-footnote` v1: tiny source line ("Source: Publisher — Title").
 * With `text`, shows it as written; otherwise, with `dataRef`, builds it from
 * the series' mandatory `source`; with neither, draws nothing. Default top is
 * the DataSound zone (90–95% of 1920).
 */
export const sourceFootnoteEntry = defineEntry({
  id: 'label.source-footnote',
  version: 1,
  name: 'Nota de fonte',
  description: 'Nota de fonte em letra miúda, montada da série de dados (data[].source) ou de um texto.',
  category: 'label',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    dataRef: { type: 'dataRef', required: false, label: 'Série' },
    text: { type: 'text', required: false, maxChars: 200, maxLines: 2, label: 'Texto (substitui a série)' },
    lang: { type: 'enum', required: false, default: 'en', values: ['en', 'pt-BR'] },
    color: { type: 'color', required: false, default: 'muted' },
    top: { type: 'integer', required: false, default: 1746, min: 0, max: 1920 },
    size: { type: 'integer', required: false, default: 24, min: 24, max: 40 },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        top: { default: 928, max: 1080, description: 'Topo do lugar de duas linhas. Uma linha só fica no fundo dele, longe da legenda.' },
        size: { default: 40, min: 40, max: 56 },
      },
    },
  },
});

/** `label.source-footnote` v2: v1 that starts inside the safe area of the vertical. Only the default of `top` changes. */
export const sourceFootnoteEntryV2 = defineEntry({
  ...sourceFootnoteEntry,
  version: 2,
  props: {
    ...sourceFootnoteEntry.props,
    top: { ...sourceFootnoteEntry.props.top, default: 1500, description: 'Duas linhas cabem até 1580, onde os aplicativos começam a cobrir a tela.' },
  },
});

export interface SourceFootnoteProps {
  dataRef?: string;
  text?: string;
  lang: 'en' | 'pt-BR';
  color: string;
  top: number;
  size: number;
}
