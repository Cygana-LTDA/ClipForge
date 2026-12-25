import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../draw.ts';
import { drawFramesField, fontField, strokeWidthField } from '../fields.ts';

/** Content and style of a drawn table, shared with the "Lousa dev" template (step kind `table`). */
export const TABLE_DRAW_FIELDS = {
  columns: { type: 'list', required: true, min: 1, max: 4, of: { type: 'text', maxChars: 12, maxLines: 1 }, label: 'Cabeçalho (colunas)' },
  rows: {
    type: 'list',
    required: true,
    min: 1,
    max: 8,
    of: {
      type: 'object',
      fields: {
        cells: { type: 'list', required: true, min: 1, max: 4, of: { type: 'text', maxChars: 14, maxLines: 1 }, label: 'Células (uma por coluna)' },
      },
    },
    label: 'Linhas',
    description: 'Uma célula por coluna, na ordem; célula que falta fica em branco e célula a mais não aparece.',
  },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor das linhas e das células' },
  headerColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do cabeçalho' },
  strokeWidth: strokeWidthField(4),
  font: fontField('hand'),
  size: { type: 'integer', required: false, default: 38, min: 24, max: 64, label: 'Tamanho do texto' },
  rowHeight: { type: 'integer', required: false, default: 84, min: 56, max: 160, label: 'Altura da linha' },
  drawFrames: drawFramesField(30),
  cellFrames: { type: 'integer', required: false, default: 5, min: 0, max: 60, label: 'Quadros entre uma célula e a próxima' },
} satisfies Record<string, PropSchema>;

/**
 * `diagram.table-draw` v1 (TableDraw): a table whose grid is drawn by hand
 * (outer box, header rule, row rules, column rules, one stroke after the
 * other) and whose cells then fade in one by one, header first. Layout in
 * table-draw/layout.ts.
 */
export const tableDrawEntry = defineEntry({
  id: 'diagram.table-draw',
  version: 1,
  name: 'Tabela desenhada',
  description: 'Tabela cujo grid é desenhado por traço e cujas células aparecem uma a uma, cabeçalho primeiro.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 70, min: 0, max: 1080, label: 'Esquerda (x)' },
    y: { type: 'integer', required: false, default: 600, min: 0, max: 1920, label: 'Topo (y)' },
    tableWidth: { type: 'integer', required: false, default: 880, min: 200, max: 1080, label: 'Largura da tabela' },
    ...TABLE_DRAW_FIELDS,
  },
  formats: { horizontal: { props: {
        x: { default: 96, max: 1920 },
        y: { default: 100, max: 1080 },
        tableWidth: { default: 1728, max: 1920, description: 'A largura se divide pelo texto mais longo de cada coluna.' },
        columns: { max: 6 },
        rows: { of: { fields: { cells: { max: 6 } } } },
        size: { default: 44, min: 40 },
        rowHeight: { default: 88, description: 'Com 88 px, seis linhas e o cabeçalho ficam acima da faixa da legenda.' },
      } } },
});

export interface TableContentProps {
  columns: string[];
  rows: { cells: string[] }[];
  color: string;
  headerColor: string;
  strokeWidth: number;
  font: DiagramFont;
  size: number;
  rowHeight: number;
  drawFrames: number;
  cellFrames: number;
}

export interface TableDrawProps extends TableContentProps {
  x: number;
  y: number;
  tableWidth: number;
}
