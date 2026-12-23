import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../../diagram/draw.ts';
import { fontField } from '../../diagram/fields.ts';

/** Content and style of a menu with a clicking cursor, shared with the "Lousa dev" template (step kind `menu`). */
export const MENU_CURSOR_FIELDS = {
  items: { type: 'list', required: true, min: 2, max: 8, of: { type: 'text', maxChars: 22, maxLines: 1 }, label: 'Itens do menu' },
  selected: { type: 'integer', required: false, default: 1, min: 0, max: 7, label: 'Item clicado (0 = primeiro)', description: 'Índice fora da lista é erro de render.' },
  font: fontField('body'),
  fontSize: { type: 'integer', required: false, default: 32, min: 24, max: 44, label: 'Tamanho do texto' },
  highlight: { type: 'color', required: false, default: 'accent', label: 'Cor do item clicado' },
  moveStart: { type: 'integer', required: false, default: 14, min: 0, max: 600, label: 'Quadro em que o cursor começa a andar' },
  moveFrames: { type: 'integer', required: false, default: 36, min: 4, max: 240, label: 'Quadros do movimento do cursor' },
  clickFrames: { type: 'integer', required: false, default: 12, min: 1, max: 60, label: 'Quadros do anel do clique' },
} satisfies Record<string, PropSchema>;

/**
 * `ui.menu-cursor` v1 (UICursor on a menu, docs/index.html#animacao-catalogo): a
 * menu that comes in, an arrow cursor that travels to one item, hovering the
 * rows it crosses, and clicks it (ring and press), leaving the item
 * highlighted with a drawn check mark. The cursor is a filled polygon, not a
 * transformed SVG, and moves on a closed-form arc (timeline.ts).
 */
export const menuCursorEntry = defineEntry({
  id: 'ui.menu-cursor',
  version: 1,
  name: 'Menu com cursor',
  description: 'Menu com um cursor que anda até um item, passa o mouse nas linhas e clica, deixando o item destacado.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 200, min: 0, max: 1080, label: 'Esquerda do menu (x)' },
    y: { type: 'integer', required: false, default: 700, min: 0, max: 1920, label: 'Topo do menu (y)' },
    menuWidth: { type: 'integer', required: false, default: 520, min: 240, max: 900, label: 'Largura do menu' },
    ...MENU_CURSOR_FIELDS,
  },
});

/** `ui.menu-cursor` v2: the text of the items is chosen by contrast with the menu, which is dark on every ground, and with the row that was clicked. */
export const menuCursorEntryV2 = defineEntry({ ...menuCursorEntry, version: 2 });

export interface MenuContentProps {
  items: string[];
  selected: number;
  font: DiagramFont;
  fontSize: number;
  highlight: string;
  moveStart: number;
  moveFrames: number;
  clickFrames: number;
}

export interface MenuCursorProps extends MenuContentProps {
  x: number;
  y: number;
  menuWidth: number;
}
