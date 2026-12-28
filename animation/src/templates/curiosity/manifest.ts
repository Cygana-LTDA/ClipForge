import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { BACKGROUND_FIELD, BROLL_FIELD, captionField, captionFieldV5, captionFieldV7, type BackdropProps, type TemplateCaption } from '../shared/fields.ts';

/**
 * `curiosity.scene` v1 — "Curiosidade pt-BR com palavra-soco" (docs/index.html#animacao-catalogo,
 * template 5; references desmontandoomundo, explicando3d): `punch` caption
 * at ~72%, optional TitleBand (dark band, yellow uppercase text, ~12%),
 * leader-line and chip labels, red arrows, SpeedBadge, the "COMENTA X" CTA and
 * the @handle watermark over a B-roll (an image with Ken Burns, or video
 * frames). No 3D characters (out of scope): the visual is the picture plus
 * annotations.
 *
 * Every annotation has an `at` frame, counted from the start of the scene, so
 * the scene builds up in time. Timing is by narration words or `durationFrames`.
 */
export const curiosityEntry = defineEntry({
  id: 'curiosity.scene',
  version: 1,
  name: 'Curiosidade pt-BR',
  description: 'Curiosidade com legenda punch, faixa de título, rótulos com linha-guia e chip, setas vermelhas, selo de acelerado, CTA final e @handle sobre B-roll.',
  category: 'curiosity',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 1800 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    broll: BROLL_FIELD,
    caption: captionField(['punch', 'pill'], 'punch'),
    titleBand: {
      type: 'object',
      required: false,
      label: 'Faixa de título',
      fields: {
        text: { type: 'text', required: true, maxChars: 48, maxLines: 2, label: 'Texto' },
        at: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de entrada' },
        y: { type: 'integer', required: false, default: 230, min: 120, max: 800, label: 'Centro vertical (px)' },
      },
    },
    labels: {
      type: 'list',
      required: false,
      min: 0,
      max: 4,
      label: 'Rótulos',
      of: {
        type: 'object',
        fields: {
          kind: { type: 'enum', required: false, default: 'chip', values: ['chip', 'leader'], label: 'Estilo', description: 'chip: ponto + texto num pill; leader: ponto, linha-guia e texto.' },
          text: { type: 'text', required: true, maxChars: 24, maxLines: 1, label: 'Texto' },
          at: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de entrada' },
          x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'x (centro do chip ou ponto rotulado)' },
          y: { type: 'integer', required: false, default: 900, min: 0, max: 1920, label: 'y (centro do chip ou ponto rotulado)' },
          toX: { type: 'integer', required: false, min: 0, max: 1080, label: 'Fim da linha x (leader)', description: 'Sem valor, x + 200.' },
          toY: { type: 'integer', required: false, min: 0, max: 1920, label: 'Fim da linha y (leader)', description: 'Sem valor, y − 140.' },
        },
      },
    },
    arrows: {
      type: 'list',
      required: false,
      min: 0,
      max: 4,
      label: 'Setas vermelhas',
      of: {
        type: 'object',
        fields: {
          x1: { type: 'integer', required: true, min: 0, max: 1080, label: 'Cauda x' },
          y1: { type: 'integer', required: true, min: 0, max: 1920, label: 'Cauda y' },
          x2: { type: 'integer', required: true, min: 0, max: 1080, label: 'Ponta x' },
          y2: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponta y' },
          at: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de entrada' },
          color: { type: 'color', required: false, default: '#FF2E2E', label: 'Cor' },
        },
      },
    },
    speedBadge: {
      type: 'object',
      required: false,
      label: 'Selo de acelerado',
      fields: {
        text: { type: 'text', required: false, default: '2×', maxChars: 6, maxLines: 1, label: 'Texto' },
        at: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de entrada' },
        x: { type: 'integer', required: false, default: 740, min: 0, max: 1080, label: 'Centro horizontal' },
        y: { type: 'integer', required: false, default: 520, min: 0, max: 1920, label: 'Centro vertical' },
      },
    },
    cta: {
      type: 'object',
      required: false,
      label: 'CTA final',
      fields: {
        word: { type: 'text', required: true, maxChars: 16, maxLines: 1, label: 'Palavra a comentar' },
        prefix: { type: 'text', required: false, default: 'Comenta', maxChars: 14, maxLines: 1, label: 'Verbo' },
        at: { type: 'integer', required: false, min: 0, max: 5400, label: 'Quadro de entrada', description: 'Sem valor, nos últimos 75 quadros (2,5 s) da cena.' },
        y: { type: 'integer', required: false, default: 1150, min: 0, max: 1920, label: 'Centro vertical' },
      },
    },
    handle: { type: 'text', required: false, maxChars: 30, maxLines: 1, label: '@handle', description: 'Marca d\'água fixa durante a cena.' },
    background: BACKGROUND_FIELD,
  },
});

export interface CuriosityLabel {
  kind: 'chip' | 'leader';
  text: string;
  at: number;
  x: number;
  y: number;
  toX?: number;
  toY?: number;
  /** From v4 on. */
  size?: number;
}

export interface CuriosityArrow {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  at: number;
  color: string;
}

/** `curiosity.scene` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The dots, the badge, the CTA and the title take the brand colors instead of yellow and black. The frames of v1 do not move. */
export const curiosityEntryV2 = defineEntry({
  ...curiosityEntry,
  version: 2,
  props: {
    ...curiosityEntry.props,
    caption: captionFieldV5(['punch', 'pill'], 'punch'),
    titleBand: {
      ...curiosityEntry.props.titleBand,
      fields: { ...curiosityEntry.props.titleBand.fields, textColor: { type: 'color', required: false, label: 'Cor do texto', description: 'Sem valor, accentHi, o destaque da marca sobre o escuro.' } },
    },
    accent: { type: 'color', required: false, default: 'accent', label: 'Cor de destaque', description: 'Ponto dos chips, selo de acelerado e CTA. O texto do selo e do CTA sai em branco ou preto, o que contrastar mais.' },
  },
});

/** `curiosity.scene` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const curiosityEntryV3 = defineEntry({
  ...curiosityEntryV2,
  version: 3,
  props: { ...curiosityEntryV2.props, caption: captionFieldV7(['punch', 'pill'], 'punch') },
});

const labelItem = curiosityEntry.props.labels.of;

/** `curiosity.scene` v4: v3 with the size of each label, 40 px instead of the fixed 30. */
export const curiosityEntryV4 = defineEntry({
  ...curiosityEntryV3,
  version: 4,
  props: {
    ...curiosityEntryV3.props,
    labels: {
      ...curiosityEntry.props.labels,
      of: { ...labelItem, fields: { ...labelItem.fields, size: { type: 'integer', required: false, default: 40, min: 24, max: 72, label: 'Tamanho do texto (px)' } } },
    },
  },
});

export interface CuriosityProps extends BackdropProps {
  caption: TemplateCaption;
  /** `textColor` and `accent` from v2 on; v1 is yellow, with black text. */
  titleBand?: { text: string; at: number; y: number; textColor?: string };
  accent?: string;
  labels?: CuriosityLabel[];
  arrows?: CuriosityArrow[];
  speedBadge?: { text: string; at: number; x: number; y: number };
  cta?: { word: string; prefix: string; at?: number; y: number };
  handle?: string;
}
