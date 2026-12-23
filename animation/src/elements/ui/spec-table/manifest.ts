import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';

/** Table fields, shared with the templates that embed a spec table (tech-stage). */
export const SPEC_TABLE_FIELDS = {
  columns: {
    type: 'list',
    required: true,
    min: 2,
    max: 3,
    of: { type: 'text', maxChars: 12, maxLines: 1 },
    label: 'Colunas (produtos)',
  },
  rows: {
    type: 'list',
    required: true,
    min: 1,
    max: 6,
    of: {
      type: 'object',
      fields: {
        label: { type: 'text', required: true, maxChars: 14, maxLines: 1, label: 'Especificação' },
        values: { type: 'list', required: true, min: 1, max: 3, of: { type: 'text', maxChars: 10, maxLines: 1 }, label: 'Valores (um por coluna)' },
      },
    },
    label: 'Linhas',
    description: 'Um valor por coluna, na ordem das colunas; valor que falta fica em branco e valor a mais não aparece.',
  },
  highlight: { type: 'integer', required: false, min: 0, max: 2, label: 'Coluna destacada (0 = primeira)', description: 'Sem valor, nenhuma coluna é destacada.' },
  winner: { type: 'boolean', required: false, default: true, label: 'Coroa na coluna destacada (WinnerBadge)' },
  highlightAt: { type: 'integer', required: false, default: 30, min: 0, max: 5400, label: 'Quadro do destaque' },
} satisfies Record<string, PropSchema>;

/** Of the versions whose crown has a color of its own. */
export const SPEC_TABLE_FIELDS_V2 = {
  ...SPEC_TABLE_FIELDS,
  crownColor: { type: 'color', required: false, default: 'fg', label: 'Cor da coroa' },
} satisfies Record<string, PropSchema>;

/**
 * `ui.spec-table` v1 (SpecTableHighlight + WinnerBadge): spec table whose
 * rows come in one by one, then one column lights up in the accent color and
 * a crown pops over its header.
 */
export const specTableEntry = defineEntry({
  id: 'ui.spec-table',
  version: 1,
  name: 'Tabela de specs',
  description: 'Tabela de especificações com coluna destacada e coroa no vencedor.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    ...SPEC_TABLE_FIELDS,
    top: { type: 'integer', required: false, default: 560, min: 160, max: 1400, label: 'Topo da tabela' },
    accent: { type: 'color', required: false, default: 'accent', label: 'Cor do destaque' },
  },
});

/** `ui.spec-table` v2: v1 with the color of the crown as a prop; the yellow of v1 is now a choice of the document. */
export const specTableEntryV2 = defineEntry({
  ...specTableEntry,
  version: 2,
  props: { ...specTableEntry.props, crownColor: SPEC_TABLE_FIELDS_V2.crownColor },
});

export interface SpecRow {
  label: string;
  values: string[];
}

export interface SpecTableFieldProps {
  columns: string[];
  rows: SpecRow[];
  highlight?: number;
  winner: boolean;
  highlightAt: number;
  /** From v2 on. */
  crownColor?: string;
}

export interface SpecTableProps extends SpecTableFieldProps {
  top: number;
  accent: string;
}
