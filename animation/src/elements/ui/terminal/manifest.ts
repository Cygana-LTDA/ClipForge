import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { LINE_KINDS, type LineKind } from './timeline.ts';

/** Content and style of a terminal window, shared with the "Lousa dev" template (step kind `terminal`). */
export const TERMINAL_FIELDS = {
  lines: {
    type: 'list',
    required: true,
    min: 1,
    max: 12,
    of: {
      type: 'object',
      fields: {
        text: { type: 'text', required: true, maxChars: 44, maxLines: 1, label: 'Texto da linha' },
        kind: { type: 'enum', required: false, default: 'command', values: [...LINE_KINDS], label: 'Tipo', description: 'command é digitada caractere a caractere depois do prompt; output e error aparecem inteiras.' },
      },
    },
    label: 'Linhas',
    description: 'Cada item ocupa uma linha da janela, sem quebra. A JetBrains Mono ocupa 0,6 do tamanho por caractere: em 880 px de janela, 44 caracteres cabem até o tamanho 30; com tamanho maior, encurte o texto (o lint acusa texto cortado).',
  },
  title: { type: 'text', required: false, maxChars: 28, maxLines: 1, label: 'Título da janela' },
  prompt: { type: 'text', required: false, maxChars: 8, maxLines: 1, default: '$', label: 'Prompt dos comandos' },
  fontSize: { type: 'integer', required: false, default: 30, min: 24, max: 40, label: 'Tamanho do texto' },
  charFrames: { type: 'integer', required: false, default: 1, min: 1, max: 6, label: 'Quadros por caractere digitado' },
  lineGap: { type: 'integer', required: false, default: 14, min: 0, max: 90, label: 'Pausa antes de um novo comando' },
  cursor: { type: 'boolean', required: false, default: true, label: 'Cursor de bloco' },
  enterFrames: { type: 'integer', required: false, default: 10, min: 0, max: 60, label: 'Quadros da entrada da janela' },
} satisfies Record<string, PropSchema>;

/**
 * `ui.terminal` v1 (Terminal, docs/index.html#animacao-catalogo): a terminal window
 * with the three macOS traffic-light buttons, a title and lines typed one
 * after another in JetBrains Mono. The window has its final size from the
 * first frame (it never grows); commands type character by character and
 * output lines appear whole. Timeline in terminal/timeline.ts.
 */
export const terminalEntry = defineEntry({
  id: 'ui.terminal',
  version: 1,
  name: 'Terminal',
  description: 'Janela de terminal com semáforo macOS e linhas digitadas, em JetBrains Mono.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 70, min: 0, max: 1080, label: 'Esquerda (x)' },
    y: { type: 'integer', required: false, default: 600, min: 0, max: 1920, label: 'Topo (y)' },
    termWidth: { type: 'integer', required: false, default: 880, min: 400, max: 1000, label: 'Largura da janela' },
    ...TERMINAL_FIELDS,
  },
});

/** `ui.terminal` v2: the text of the commands is chosen by contrast with the window, which is dark on every ground. */
export const terminalEntryV2 = defineEntry({ ...terminalEntry, version: 2 });

export interface TerminalContentProps {
  lines: { text: string; kind: LineKind }[];
  title?: string;
  prompt: string;
  fontSize: number;
  charFrames: number;
  lineGap: number;
  cursor: boolean;
  enterFrames: number;
}

export interface TerminalProps extends TerminalContentProps {
  x: number;
  y: number;
  termWidth: number;
}
