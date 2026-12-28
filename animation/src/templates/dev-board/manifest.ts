import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import type { PropSchema } from '../../manifest/types.ts';
import { BIT_BOXES_FIELDS, type BitBoxesContentProps } from '../../elements/diagram/bit-boxes/manifest.ts';
import { CURVED_ARROW_FIELDS, type CurvedArrowProps } from '../../elements/diagram/curved-arrow/manifest.ts';
import { FLOWCHART_FIELDS, type FlowchartContentProps } from '../../elements/diagram/flowchart/manifest.ts';
import { HAND_ANNOTATION_STYLE_FIELDS, type AnnotationStyleProps } from '../../elements/diagram/hand-annotation/manifest.ts';
import { ICON_CONTENT_FIELDS, type IconContentProps } from '../../elements/diagram/icon-draw/manifest.ts';
import { LINE_DRAW_FIELDS, type LineDrawProps } from '../../elements/diagram/line-draw/manifest.ts';
import { TABLE_DRAW_FIELDS, type TableContentProps } from '../../elements/diagram/table-draw/manifest.ts';
import { TREE_FIELDS, type TreeContentProps } from '../../elements/diagram/tree/manifest.ts';
import { CAPTION_FIELDS, CAPTION_FIELDS_V5, CAPTION_FIELDS_V7, type CaptionFieldProps } from '../../elements/text/caption/manifest.ts';
import { TYPEWRITER_FIELDS, type TypewriterContentProps } from '../../elements/text/typewriter/manifest.ts';
import { MENU_CURSOR_FIELDS, type MenuContentProps } from '../../elements/ui/menu-cursor/manifest.ts';
import { TERMINAL_FIELDS, type TerminalContentProps } from '../../elements/ui/terminal/manifest.ts';

export const STEP_KINDS = ['icon', 'line', 'arrow', 'table', 'tree', 'flowchart', 'bits', 'terminal', 'menu', 'text', 'circle', 'underline', 'scribble'] as const;
export type StepKind = (typeof STEP_KINDS)[number];

/** Payload prop each step kind reads (circle, underline and scribble share `annotation`). */
export const STEP_PAYLOAD: Record<StepKind, string> = {
  icon: 'icon',
  line: 'line',
  arrow: 'arrow',
  table: 'table',
  tree: 'tree',
  flowchart: 'flowchart',
  bits: 'bits',
  terminal: 'terminal',
  menu: 'menu',
  text: 'text',
  circle: 'annotation',
  underline: 'annotation',
  scribble: 'annotation',
};

const payload = (fields: Record<string, PropSchema>, label: string, description?: string): PropSchema => ({
  type: 'object',
  required: false,
  label,
  ...(description ? { description } : {}),
  fields,
});

/**
 * `dev-board.scene` v1 — "Lousa dev" (docs/index.html#animacao-catalogo, template 3): a
 * black board in handwriting (Caveat), a small orange label (~14%), a title
 * typed word by word (17–23%) with a dashed underline, and a diagram canvas
 * (25–80%) that builds up over a long take, with no cuts, from a list of
 * timed STEPS: draw an icon, a table, an arrow, a tree, a flowchart, bit
 * boxes, open a terminal, click a menu, write text, circle/underline/scribble
 * something. An optional pencil (pen) follows the stroke being drawn.
 *
 * Step timing is `from` (a frame of the scene) OR `wordStart` (a narration
 * word index: the step starts when that word does). `frames`, or `wordEnd`
 * (the step ends when that word does), stretch the step's own animation to
 * that many frames; without them it runs at its natural speed. The temporal
 * authority stays the transcript: a word step reads the word frames of the
 * composition, never a time in the props.
 *
 * Coordinates are relative to the canvas (0,0 = top-left, 880 x 1056 px).
 * A prop schema cannot express "this kind needs that payload"; a step whose
 * payload is missing, whose timing is contradictory or whose indexes point
 * outside their lists fails the render with `runtime.render_failed` and the
 * step index, never silently drawing something else.
 */
export const devBoardEntry = defineEntry({
  id: 'dev-board.scene',
  version: 1,
  name: 'Lousa dev',
  description: 'Lousa preta manuscrita com rótulo laranja, título digitado e um canvas de diagrama que se constrói passo a passo (ícones, tabelas, setas, árvores, fluxogramas, bits, terminal, menu).',
  category: 'dev-board',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, maxChars: 32, maxLines: 1, label: 'Rótulo laranja (~14%)' },
    labelSize: { type: 'integer', required: false, default: 38, min: 24, max: 72, label: 'Tamanho do rótulo' },
    labelColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do rótulo' },
    title: { type: 'text', required: false, maxChars: 90, maxLines: 2, label: 'Título digitado (17–23%)' },
    titleSize: { type: 'integer', required: false, default: 84, min: 40, max: 120, label: 'Tamanho do título' },
    titleColor: { type: 'color', required: false, default: 'fg', label: 'Cor do título' },
    titleFrom: { type: 'integer', required: false, default: 0, min: 0, max: 600, label: 'Quadro da primeira palavra do título', description: 'O primeiro quadro da cena já mostra o rótulo e a primeira palavra (regra do gancho do lint); atrase só se houver algo mais no quadro 0.' },
    titleFramesPerWord: { type: 'integer', required: false, default: 7, min: 1, max: 60, label: 'Quadros por palavra do título' },
    titleUnderline: { type: 'boolean', required: false, default: true, label: 'Sublinhado tracejado do título' },
    steps: {
      type: 'list',
      required: false,
      min: 1,
      max: 40,
      of: {
        type: 'object',
        fields: {
          kind: { type: 'enum', required: true, values: [...STEP_KINDS], label: 'O que desenhar', description: 'Cada tipo lê a prop de mesmo nome (circle, underline e scribble leem annotation).' },
          from: { type: 'integer', required: false, min: 0, max: 5400, label: 'Quadro de início (na cena)', description: 'Use from OU wordStart.' },
          wordStart: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração em que começa (índice)', description: 'O passo começa quando essa palavra começa. Sem narração ou com índice inexistente, o render falha.' },
          wordEnd: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração em que termina (índice)', description: 'Com wordStart: estica a animação do passo até o fim dessa palavra. Não combina com frames.' },
          frames: { type: 'integer', required: false, min: 1, max: 3600, label: 'Duração do passo (quadros)', description: 'Estica ou comprime a animação natural do passo a esse tamanho.' },
          until: { type: 'integer', required: false, min: 1, max: 5400, label: 'Quadro em que o passo some (na cena)', description: 'O passo desaparece (some em 8 quadros) nesse quadro, para liberar o canvas numa tomada longa. Use until OU untilWord.' },
          untilWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração em que o passo some (índice)', description: 'O passo some quando essa palavra começa.' },
          x: { type: 'integer', required: false, default: 0, min: 0, max: 880, label: 'x no canvas' },
          y: { type: 'integer', required: false, default: 0, min: 0, max: 1056, label: 'y no canvas' },
          width: { type: 'integer', required: false, min: 20, max: 880, label: 'Largura', description: 'Sem valor: até a borda direita do canvas (menu: 520). Obrigatória em circle, underline e scribble (largura do alvo).' },
          height: { type: 'integer', required: false, min: 20, max: 1056, label: 'Altura', description: 'Obrigatória em circle, underline e scribble (altura do alvo).' },
          icon: payload(ICON_CONTENT_FIELDS, 'Ícone (kind icon)'),
          line: payload(LINE_DRAW_FIELDS, 'Traço (kind line)', 'Pontos em coordenadas do canvas.'),
          arrow: payload(CURVED_ARROW_FIELDS, 'Seta curva (kind arrow)', 'Pontos em coordenadas do canvas.'),
          table: payload(TABLE_DRAW_FIELDS, 'Tabela (kind table)'),
          tree: payload(TREE_FIELDS, 'Árvore (kind tree)'),
          flowchart: payload(FLOWCHART_FIELDS, 'Fluxograma (kind flowchart)'),
          bits: payload(BIT_BOXES_FIELDS, 'Bits (kind bits)'),
          terminal: payload(TERMINAL_FIELDS, 'Terminal (kind terminal)'),
          menu: payload(MENU_CURSOR_FIELDS, 'Menu com cursor (kind menu)'),
          text: payload(TYPEWRITER_FIELDS, 'Texto digitado (kind text)'),
          annotation: { ...payload(HAND_ANNOTATION_STYLE_FIELDS, 'Estilo da anotação (circle, underline, scribble)'), default: {} },
        },
      },
      label: 'Passos do canvas',
      description: 'Em ordem de aparição; cada passo permanece na tela depois de desenhado.',
    },
    pen: {
      type: 'boolean',
      required: false,
      default: false,
      label: 'Lápis que segue o traço',
      description: 'Lápis em arte de linha na ponta do traço em desenho. É decorativo e opcional: o lint mede o contraste sob ele, e um lápis que cruza um texto curto pode acusar lint.contrast.low. Se acusar, desligue ou afaste os passos.',
    },
    caption: {
      type: 'object',
      required: false,
      default: {},
      label: 'Legenda (opcional)',
      description: 'Sobre o canvas, na altura padrão do modo (~64%). Modo none: sem legenda.',
      fields: {
        mode: { type: 'enum', required: false, default: 'none', values: ['none', 'punch', 'pill', 'minimal'], label: 'Modo' },
        ...CAPTION_FIELDS,
      },
    },
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
  },
});

/** `dev-board.scene` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The frames of v1 do not move. */
export const devBoardEntryV2 = defineEntry({
  ...devBoardEntry,
  version: 2,
  props: { ...devBoardEntry.props, caption: { ...devBoardEntry.props.caption, fields: { ...devBoardEntry.props.caption.fields, ...CAPTION_FIELDS_V5 } } },
});

/** `dev-board.scene` v3: the laptop icon with its base closed (`diagram.icon-draw` v2). Same props. */
export const devBoardEntryV3 = defineEntry({
  ...devBoardEntryV2,
  version: 3,
});

/** `dev-board.scene` v4: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v3 do not move. */
export const devBoardEntryV4 = defineEntry({
  ...devBoardEntryV3,
  version: 4,
  props: { ...devBoardEntryV3.props, caption: { ...devBoardEntry.props.caption, fields: { ...devBoardEntry.props.caption.fields, ...CAPTION_FIELDS_V7 } } },
});

export interface DevBoardStep {
  kind: StepKind;
  from?: number;
  wordStart?: number;
  wordEnd?: number;
  frames?: number;
  until?: number;
  untilWord?: number;
  x: number;
  y: number;
  width?: number;
  height?: number;
  icon?: IconContentProps;
  line?: LineDrawProps;
  arrow?: CurvedArrowProps;
  table?: TableContentProps;
  tree?: TreeContentProps;
  flowchart?: FlowchartContentProps;
  bits?: BitBoxesContentProps;
  terminal?: TerminalContentProps;
  menu?: MenuContentProps;
  text?: TypewriterContentProps;
  annotation: AnnotationStyleProps;
}

export interface DevBoardCaption extends CaptionFieldProps {
  mode: 'none' | 'punch' | 'pill' | 'minimal';
}

export interface DevBoardProps {
  label?: string;
  labelSize: number;
  labelColor: string;
  title?: string;
  titleSize: number;
  titleColor: string;
  titleFrom: number;
  titleFramesPerWord: number;
  titleUnderline: boolean;
  steps?: DevBoardStep[];
  pen: boolean;
  caption: DevBoardCaption;
  background: string;
}
