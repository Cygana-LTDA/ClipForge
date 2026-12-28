import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';

export const TIMELINE_CURRENT = ['block', 'text'] as const;

/**
 * `data.timeline-scroll` v1: a vertical line of milestones or steps; the camera stops at each one and
 * scrolls to the next. A year or a number in an item is a fact: cite its source on screen
 * (label.source-footnote).
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const timelineScrollEntry = defineEntry({
  id: 'data.timeline-scroll',
  version: 1,
  name: 'Linha do tempo que rola',
  description: 'Etapas ou marcos numa linha vertical; a câmera para em cada um e rola até o próximo. O atual fica cheio ou em destaque.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 1800 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    items: {
      type: 'list',
      required: true,
      min: 2,
      max: 8,
      label: 'Etapas ou marcos',
      of: {
        type: 'object',
        fields: {
          title: { type: 'text', required: true, maxChars: 18, maxLines: 1, label: 'Título' },
          text: { type: 'text', required: false, maxChars: 60, maxLines: 2, label: 'Texto' },
        },
      },
    },
    hold: { type: 'integer', required: false, default: 45, min: 10, max: 300, label: 'Quadros parado em cada um' },
    scroll: { type: 'integer', required: false, default: 9, min: 4, max: 60, label: 'Quadros rolando' },
    cueWords: cueWordsField(8, 'etapa'),
    current: { type: 'enum', required: false, default: 'block', values: [...TIMELINE_CURRENT], label: 'Etapa atual', description: '`block` enche o card na cor da marca; `text` só pinta o título.' },
    y: { type: 'integer', required: false, default: 780, min: 400, max: 1100, label: 'Altura em que a câmera para (px)' },
  },
  formats: {
    horizontal: {
      props: {
        items: { of: { fields: { text: { maxLines: 3 } } } },
        y: { default: 390, min: 280, max: 800, description: 'Meio do conjunto, linha e cards.' },
      },
    },
  },
});

/** `data.timeline-scroll` v2: v1 that may start already stopped at any item, for a scene that goes on from the one before. */
export const timelineScrollEntryV2 = defineEntry({
  ...timelineScrollEntry,
  version: 2,
  props: {
    ...timelineScrollEntry.props,
    startIndex: { type: 'integer', required: false, default: 0, min: 0, max: 7, label: 'Começa parada em (índice)', description: '0 é a primeira etapa. A cena abre com esta já no lugar, sem rolar até ela, e segue para a próxima. Em cueWords, as palavras das etapas até aqui não contam.' },
  },
});

export interface TimelineScrollProps {
  items: { title: string; text?: string }[];
  hold: number;
  scroll: number;
  cueWords?: number[];
  current: (typeof TIMELINE_CURRENT)[number];
  y: number;
  /** From v2 on. */
  startIndex?: number;
}
