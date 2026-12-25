import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../draw.ts';
import { drawFramesField, fontField, strokeWidthField } from '../fields.ts';
import { ICON_NAMES, type IconName } from './icons.ts';

/** Content and style of a drawn icon (no placement), shared with the "Lousa dev" template (step kind `icon`). */
export const ICON_CONTENT_FIELDS = {
  name: { type: 'enum', required: true, values: [...ICON_NAMES], label: 'Ícone' },
  size: { type: 'integer', required: false, default: 240, min: 80, max: 700, label: 'Tamanho (px)' },
  label: { type: 'text', required: false, maxChars: 16, maxLines: 1, label: 'Rótulo', description: 'Texto manuscrito centrado sob o ícone, que aparece quando o traço termina.' },
  labelSize: { type: 'integer', required: false, default: 44, min: 24, max: 96, label: 'Tamanho do rótulo' },
  font: fontField('hand', 'Fonte do rótulo'),
  color: { type: 'color', required: false, default: 'fg', label: 'Cor' },
  strokeWidth: strokeWidthField(6),
  drawFrames: drawFramesField(36),
} satisfies Record<string, PropSchema>;

/**
 * `diagram.icon-draw` v1: one of the engine's own line icons (server,
 * database, cloud, laptop, browser, lock, gear, code, user, cpu, folder, file,
 * key, bug, globe) drawn stroke by stroke, with an optional handwritten
 * label. Not in the original P2 list: the dev board needs "icons drawn by
 * stroke" (docs/index.html#animacao-catalogo), and `data.ghost-icon` is a faint,
 * non-drawing backdrop with a different icon set.
 */
export const iconDrawEntry = defineEntry({
  id: 'diagram.icon-draw',
  version: 1,
  name: 'Ícone desenhado',
  description: 'Ícone de traço (servidor, banco, nuvem, notebook, navegador…) que se desenha linha a linha, com rótulo manuscrito opcional.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 420, min: 0, max: 1080, label: 'Canto esquerdo (x)' },
    y: { type: 'integer', required: false, default: 700, min: 0, max: 1920, label: 'Topo (y)' },
    ...ICON_CONTENT_FIELDS,
  },
  formats: { horizontal: { props: {
        x: { default: 800, max: 1920 },
        y: { default: 190, max: 1080 },
        size: { default: 320 },
        labelSize: { default: 56, min: 40 },
      } } },
});

/** `diagram.icon-draw` v2: the laptop with its base closed. Same props; the other icons draw the same pixels. */
export const iconDrawEntryV2 = defineEntry({
  ...iconDrawEntry,
  version: 2,
});

export interface IconContentProps {
  name: IconName;
  size: number;
  label?: string;
  labelSize: number;
  font: DiagramFont;
  color: string;
  strokeWidth: number;
  drawFrames: number;
}

export interface IconDrawProps extends IconContentProps {
  x: number;
  y: number;
}
