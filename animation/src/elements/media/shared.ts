/**
 * Manifest fields and prop types shared by the media elements and by the
 * templates that draw a B-roll (keyword-pill, curiosity, story.*). No JSX, so
 * the manifest build imports it without a bundler.
 *
 * Assets are project assets referenced by id (`asset` props, validated in
 * both validators against the project's assets and their kind); the renderer
 * gets the file path and SHA-256 in `assets[]` of the render input.
 */

import type { PropChange, PropSchema } from '../../manifest/types.ts';
import { KEN_BURNS_EASINGS, type KenBurnsEasing } from './motion.ts';

/** The box the picture is drawn in; the default is the whole 1080 × 1920 frame. */
export const MEDIA_RECT_FIELDS = {
  x: { type: 'integer', required: false, default: 0, min: 0, max: 1080, label: 'Esquerda (px)' },
  y: { type: 'integer', required: false, default: 0, min: 0, max: 1920, label: 'Topo (px)' },
  width: { type: 'integer', required: false, default: 1080, min: 8, max: 1080, label: 'Largura (px)' },
  height: { type: 'integer', required: false, default: 1920, min: 8, max: 1920, label: 'Altura (px)' },
} satisfies Record<string, PropSchema>;

/** `formats.horizontal.props` of the box: the whole 1920 × 1080 frame. */
export const MEDIA_RECT_HORIZONTAL = {
  x: { max: 1920 },
  y: { max: 1080 },
  width: { default: 1920, max: 1920 },
  height: { default: 1080, max: 1080 },
} satisfies Record<string, PropChange>;

export interface MediaRectProps {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const FIT_VALUES = ['cover', 'contain'] as const;
export type MediaFit = (typeof FIT_VALUES)[number];
/**
 * `whole`: the picture entire, over itself enlarged, out of focus and darkened, so an upright photo fills a lying
 * screen with no bars and no cut. Offered only in the horizontal.
 */
export type PictureFit = MediaFit | 'whole';
/** `travel`: the picture as wide as the box, and the camera goes over its height. Only in media.ken-burns, in the horizontal. */
export type KenBurnsFit = PictureFit | 'travel';

const WHOLE_FIT = 'whole mostra a imagem inteira sobre ela mesma ampliada e desfocada, sem barras: é a saída para foto ou vídeo em pé, e focusX encosta a imagem num lado para o texto ficar no outro.';
/** `formats.horizontal.props` of the look, for a still image or a video. */
export const MEDIA_LOOK_HORIZONTAL = {
  fit: { values: [...FIT_VALUES, 'whole'], description: `cover enche a caixa cortando o excesso; contain mostra a imagem inteira sobre \`background\`; ${WHOLE_FIT}` },
} satisfies Record<string, PropChange>;
/** The same for media.ken-burns, which can also go over an upright photo. */
export const KEN_BURNS_LOOK_HORIZONTAL = {
  fit: {
    values: [...FIT_VALUES, 'whole', 'travel'],
    description: `cover enche a caixa cortando o excesso; contain mostra a imagem inteira sobre \`background\`; ${WHOLE_FIT} travel percorre a foto em pé na largura da caixa, de fromY a toY (0 é o topo, 100 a base).`,
  },
} satisfies Record<string, PropChange>;

/** How the picture sits in its box and how much it is darkened (so text on top keeps its contrast). */
export const MEDIA_LOOK_FIELDS = {
  fit: { type: 'enum', required: false, default: 'cover', values: [...FIT_VALUES], label: 'Ajuste', description: 'cover enche a caixa cortando o excesso; contain mostra a imagem inteira sobre `background`.' },
  focusX: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco horizontal (%)', description: 'Parte da imagem mantida quando o cover corta.' },
  focusY: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco vertical (%)' },
  dim: { type: 'integer', required: false, default: 0, min: 0, max: 90, label: 'Escurecer (%)', description: 'Camada preta por cima, para o texto manter o contraste.' },
  background: { type: 'color', required: false, default: 'bg', label: 'Fundo (atrás de contain)' },
} satisfies Record<string, PropSchema>;

/** The same without a color behind: nothing is painted there unless the author asks. From v2 of media.image and media.ken-burns on. */
export const MEDIA_LOOK_FIELDS_V2 = {
  ...MEDIA_LOOK_FIELDS,
  fit: { ...MEDIA_LOOK_FIELDS.fit, description: 'cover enche a caixa cortando o excesso; contain mostra a imagem inteira, e a sobra fica com `background`.' },
  background: { type: 'color', required: false, label: 'Cor atrás da imagem', description: 'Aparece na sobra do contain e nas partes transparentes do arquivo. Sem valor, nada: ali se vê a camada de baixo.' },
} satisfies Record<string, PropSchema>;

export interface MediaLookProps {
  fit: PictureFit;
  focusX: number;
  focusY: number;
  dim: number;
  /** Optional from v2 on. */
  background?: string;
}

/** Zoom and pan of a Ken Burns (percent of the box for the focus points). */
export const KEN_BURNS_FIELDS = {
  zoomFrom: { type: 'number', required: false, default: 1, min: 1, max: 3, label: 'Zoom inicial' },
  zoomTo: { type: 'number', required: false, default: 1.18, min: 1, max: 3, label: 'Zoom final' },
  fromX: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco inicial x (%)' },
  fromY: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco inicial y (%)' },
  toX: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco final x (%)' },
  toY: { type: 'integer', required: false, default: 50, min: 0, max: 100, label: 'Foco final y (%)' },
  easing: { type: 'enum', required: false, default: 'ease-in-out', values: [...KEN_BURNS_EASINGS], label: 'Curva' },
} satisfies Record<string, PropSchema>;

const way = (label: string, base: string, edges: string): PropSchema => ({ type: 'integer', required: false, min: 0, max: 100, label, description: `Onde a câmera está sobre a imagem: ${edges}. Sem valor, ${base}.` });
const ACROSS = '0 na borda esquerda, 100 na direita';
const DOWN = '0 no topo, 100 na base';

/**
 * The camera of media.ken-burns v2: `from` and `to` are places over the whole picture, from edge to edge, so what the
 * cover cut is part of the way and the camera moves with a zoom of 1 too.
 */
export const KEN_BURNS_FIELDS_V2 = {
  ...KEN_BURNS_FIELDS,
  fromX: way('Começo na horizontal (%)', 'focusX', ACROSS),
  fromY: way('Começo na vertical (%)', 'focusY', DOWN),
  toX: way('Fim na horizontal (%)', 'focusX', ACROSS),
  toY: way('Fim na vertical (%)', 'focusY', DOWN),
} satisfies Record<string, PropSchema>;

export interface KenBurnsFieldProps {
  zoomFrom: number;
  zoomTo: number;
  fromX: number;
  fromY: number;
  toX: number;
  toY: number;
  easing: KenBurnsEasing;
}

/**
 * The `broll` object of the templates: a project image (Ken Burns by default)
 * or video (pre-extracted frames) behind everything else. Videos play at real
 * speed from `startSeconds`; images move with the Ken Burns fields.
 */
export const BROLL_FIELDS = {
  asset: { type: 'asset', required: true, kinds: ['image', 'video'], label: 'Imagem ou vídeo (B-roll)' },
  motion: { type: 'enum', required: false, default: 'ken-burns', values: ['ken-burns', 'static'], label: 'Movimento (imagem)' },
  ...KEN_BURNS_FIELDS,
  startSeconds: { type: 'number', required: false, default: 0, min: 0, max: 3600, label: 'Início no vídeo (s)' },
  loop: { type: 'boolean', required: false, default: true, label: 'Repetir o vídeo' },
  focusX: MEDIA_LOOK_FIELDS.focusX,
  focusY: MEDIA_LOOK_FIELDS.focusY,
  dim: { type: 'integer', required: false, default: 25, min: 0, max: 90, label: 'Escurecer (%)', description: 'Camada preta sobre o B-roll para o texto manter o contraste.' },
} satisfies Record<string, PropSchema>;

export interface BrollFieldProps extends KenBurnsFieldProps {
  asset: string;
  motion: 'ken-burns' | 'static';
  startSeconds: number;
  loop: boolean;
  focusX: number;
  focusY: number;
  dim: number;
}
