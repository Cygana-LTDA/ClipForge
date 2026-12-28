import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { captionField, captionFieldV5, captionFieldV7, type TemplateCaption } from '../../shared/fields.ts';
import { FLOW_ICON_NAMES } from './icons.ts';

/**
 * `flow.handoff` v1 — «Empurra-empurra» (first story: Lotus Squad animation 01,
 * approved 15/12/2026). A case (a support ticket, an order, a record) goes from
 * hand to hand between parties that do not talk to each other; the fault shows
 * up ON THE LINK between two of them; someone follows the wire and fixes it;
 * the parties become one team; the brand closes.
 *
 * One stage for the whole story. Every scene picks a `phase` and receives the
 * SAME story props (patient, parties, ticket, fault, trace, fix, merge, close);
 * each phase's first frame is derived from those props, so the last frame of
 * phase N equals the first frame of phase N+1 and a hard cut does not jump
 * (tests/flow-handoff.test.ts checks it). Only the bounce scenes carry their own
 * `hops`, `queue`, `clock` and `reopened` (the author keeps `queue.to`/`clock.to`
 * of a scene equal to the next scene's `from`).
 *
 * Event timing: optional `…AtWord` props are ABSOLUTE transcript word indexes
 * (the temporal authority, like caption keywords): the event starts on that
 * word's first frame. A word outside the scene, or no narration (a preview),
 * falls back to the phase's default moment, so a payoff is never dropped. The
 * validator cannot compare an index with the transcript (same as `keywords`);
 * there are no frame props, hence no SCENE_FRAME_PROPS entry.
 *
 * A published version is immutable: a change of props, duration rule or of any
 * pixel of an existing frame needs `version: 2` next to this one
 * (references/new-template.md, "Versões").
 */

export const HANDOFF_PHASES = ['bounce', 'fault', 'trace', 'mismatch', 'fix', 'merge', 'close'] as const;
export type HandoffPhase = (typeof HANDOFF_PHASES)[number];

/** Where the ticket is or goes: the patient or one of the parties, in list order. */
export const HANDOFF_SLOTS = ['patient', 'party1', 'party2', 'party3'] as const;
export type HandoffSlot = (typeof HANDOFF_SLOTS)[number];
export const HANDOFF_PARTY_SLOTS = ['party1', 'party2', 'party3'] as const;
export type HandoffPartySlot = (typeof HANDOFF_PARTY_SLOTS)[number];

const WORD = { type: 'integer', required: false, min: 0, max: 99999 } as const;
const wordField = (label: string, description: string): PropSchema => ({ ...WORD, label, description });
const ICON = (fallback?: string): PropSchema => ({
  type: 'enum',
  required: fallback === undefined,
  ...(fallback === undefined ? {} : { default: fallback }),
  values: [...FLOW_ICON_NAMES],
  label: 'Ícone',
});
const NODE_LABEL = { type: 'text', required: true, maxChars: 12, maxLines: 1, label: 'Rótulo', description: 'Caixa alta automática; até 12 caracteres para caber sob o card.' } as const;

export const handoffEntry = defineEntry({
  id: 'flow.handoff',
  version: 1,
  name: 'Empurra-empurra (fluxo entre partes)',
  description:
    'Um caso passa de mão em mão entre partes que não conversam, o defeito aparece na ligação entre duas delas, alguém segue o fio e conserta, e as partes viram um time; fecha com o logotipo. Um palco só, com estado contínuo entre cortes: cada cena escolhe uma fase.',
  category: 'flow',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  // alpha: false — the template paints the full-frame backdrop of the stage.
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    phase: {
      type: 'enum',
      required: true,
      values: [...HANDOFF_PHASES],
      label: 'Fase',
      description:
        'bounce: o caso ricocheteia; fault: escurece e aproxima o defeito na ligação; trace: um lápis segue o fio e o endereço novo é digitado; mismatch: volta ao palco inteiro e mostra quem procura o antigo; fix: conserta e acende; merge: as partes viram um time; close: o logotipo.',
    },
    overline: { type: 'text', required: false, maxChars: 28, maxLines: 1, label: 'Sobretítulo', description: 'Caixa alta espaçada em accentHi, com traço curto antes (ex.: CAIXA PAROU). Visível desde o quadro 0.' },
    patient: {
      type: 'object',
      required: true,
      label: 'Paciente (centro)',
      description: 'Quem sofre o problema; fica no centro do palco.',
      fields: {
        label: NODE_LABEL,
        icon: ICON('register'),
        status: { type: 'text', required: false, maxChars: 10, maxLines: 1, label: 'Estado', description: 'Carimbo cinza no card até o conserto (ex.: PAROU).' },
      },
    },
    parties: {
      type: 'list',
      required: true,
      min: 2,
      max: 3,
      label: 'Partes',
      description: 'Na ordem party1, party2, party3: com 3, esquerda, topo e direita; com 2, esquerda e direita.',
      of: { type: 'object', fields: { label: NODE_LABEL, icon: ICON() } },
    },
    ticket: {
      type: 'object',
      required: true,
      label: 'Chamado',
      fields: {
        text: { type: 'text', required: true, maxChars: 22, maxLines: 1, label: 'Texto do card' },
        at: { type: 'enum', required: false, default: 'patient', values: [...HANDOFF_SLOTS], label: 'Onde está no início da cena (bounce)' },
        reopenedLabel: { type: 'text', required: false, default: 'REABERTO', maxChars: 12, maxLines: 1, label: 'Rótulo do contador' },
      },
    },
    hops: {
      type: 'list',
      required: false,
      default: [],
      min: 0,
      max: 8,
      label: 'Saltos (bounce)',
      description: 'Cada salto: quem está com o card diz a fala (balão) e o manda para `to`. Sem atWord, os saltos se espalham pela cena, cada um mais rápido (accelerate); o primeiro já está saindo no quadro 0.',
      of: {
        type: 'object',
        fields: {
          to: { type: 'enum', required: true, values: [...HANDOFF_SLOTS], label: 'Para' },
          say: { type: 'text', required: false, maxChars: 22, maxLines: 1, label: 'Fala de quem manda' },
          atWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra (índice)' },
        },
      },
    },
    accelerate: { type: 'number', required: false, default: 0.75, min: 0.5, max: 1, label: 'Aceleração', description: 'Cada salto sem palavra dura esta fração do anterior.' },
    settle: { type: 'boolean', required: false, default: false, label: 'Para no meio (bounce)', description: 'Depois do último salto, o card para entre as partes, sem dono (a cena seguinte em fault parte daí).' },
    reopened: {
      type: 'object',
      required: false,
      label: 'Contador de reaberturas (bounce)',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 9, label: 'No início' },
        to: { type: 'integer', required: true, min: 0, max: 9, label: 'No fim', description: 'Sobe a cada salto da cena.' },
      },
    },
    queue: {
      type: 'object',
      required: false,
      default: { from: 0, to: 0 },
      label: 'Fila sob o paciente',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 12, label: 'No início' },
        to: { type: 'integer', required: true, min: 0, max: 12, label: 'No fim', description: 'Uma pessoa entra por vez ao longo da cena; na fase fix, a fila sai pela direita.' },
      },
    },
    clock: {
      type: 'object',
      required: false,
      label: 'Relógio (canto)',
      fields: {
        from: { type: 'text', required: true, minChars: 5, maxChars: 5, maxLines: 1, label: 'HH:MM no início' },
        to: { type: 'text', required: true, minChars: 5, maxChars: 5, maxLines: 1, label: 'HH:MM no fim', description: 'Avança minuto a minuto ao longo da cena; igual ao início, o relógio para.' },
      },
    },
    fault: {
      type: 'object',
      required: false,
      label: 'Defeito (fault em diante)',
      fields: {
        party: { type: 'enum', required: true, values: [...HANDOFF_PARTY_SLOTS], label: 'Ligação com o paciente', description: 'O trecho tracejado fica no meio da ligação entre o paciente e esta parte.' },
        zoom: { type: 'number', required: false, default: 1.5, min: 1, max: 1.8, label: 'Aproximação' },
        circleAtWord: wordField('Círculo à mão (palavra)', 'Sem palavra, perto do fim da cena fault.'),
      },
    },
    trace: {
      type: 'object',
      required: false,
      label: 'Seguir o fio (trace em diante)',
      fields: {
        device: { ...ICON('router'), label: 'Aparelho no meio da ligação' },
        target: { ...ICON('printer'), label: 'Aparelho do paciente' },
        newLabel: { type: 'text', required: true, maxChars: 16, maxLines: 1, label: 'Valor novo (mono)' },
        oldLabel: { type: 'text', required: true, maxChars: 16, maxLines: 1, label: 'Valor antigo (mono)' },
        blamed: { type: 'enum', required: true, values: [...HANDOFF_PARTY_SLOTS], label: 'Quem procura o antigo (mismatch)' },
        drawAtWord: wordField('Lápis começa (palavra)', 'Sem palavra, logo no início da cena trace.'),
        typeAtWord: wordField('Digita o valor novo (palavra)', 'Sem palavra, quando o lápis termina.'),
        selectAtWord: wordField('Seleção crava no antigo (palavra)', 'Sem palavra, perto do fim da cena mismatch.'),
      },
    },
    fix: {
      type: 'object',
      required: false,
      label: 'Conserto (fix)',
      fields: {
        stamp: { type: 'text', required: false, default: 'RESOLVIDO', maxChars: 12, maxLines: 1, label: 'Carimbo' },
        atWord: wordField('Carimbo e cor da marca (palavra)', 'Sem palavra, no último terço da cena fix.'),
      },
    },
    merge: {
      type: 'object',
      required: false,
      label: 'Um time (merge)',
      fields: {
        members: {
          type: 'list',
          required: true,
          min: 2,
          max: 4,
          label: 'Membros',
          description: 'As partes deslizam para os primeiros lugares; os membros a mais crescem do centro.',
          of: {
            type: 'object',
            fields: {
              label: { type: 'text', required: true, maxChars: 12, maxLines: 1, label: 'Rótulo' },
              sub: { type: 'text', required: false, maxChars: 12, maxLines: 1, label: 'Nome (abaixo)' },
              icon: { type: 'enum', required: false, values: [...FLOW_ICON_NAMES], label: 'Ícone', description: 'Sem valor, o da parte que desliza para este lugar.' },
              atWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Acende (palavra)', description: 'Sem palavra, os membros acendem um a um ao longo da cena.' },
            },
          },
        },
        ringAtWord: wordField('Anel fecha (palavra)', 'Sem palavra, perto do fim da cena merge.'),
      },
    },
    close: {
      type: 'object',
      required: false,
      label: 'Logotipo (close)',
      fields: {
        logo: { type: 'asset', required: true, kinds: ['image'], label: 'Símbolo (PNG transparente aprovado)' },
        word: { type: 'text', required: true, maxChars: 10, maxLines: 1, label: 'Palavra principal (LOTUS)' },
        sub: { type: 'text', required: false, maxChars: 10, maxLines: 1, label: 'Palavra de baixo, em accent (SQUAD)' },
        url: { type: 'text', required: false, maxChars: 32, maxLines: 1, label: 'Site' },
      },
    },
    tag: { type: 'text', required: false, maxChars: 28, maxLines: 1, label: 'Aviso', description: 'Texto secundário em cinza perto da base (ex.: Situação ilustrativa).' },
    caption: captionField(['pill', 'punch'], 'pill'),
    backdrop: { type: 'asset', required: false, kinds: ['image'], label: 'Imagem de fundo', description: 'Fundo estático da marca (grade e brilho), em cover. Sem ela, a cor de `background`.' },
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
  },
});

/** `flow.handoff` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The frames of v1 do not move. */
export const handoffEntryV2 = defineEntry({
  ...handoffEntry,
  version: 2,
  props: { ...handoffEntry.props, caption: captionFieldV5(['pill', 'punch'], 'pill') },
});

/** `flow.handoff` v3: the laptop with its base closed (`diagram.icon-draw` v2). Same props. */
export const handoffEntryV3 = defineEntry({
  ...handoffEntryV2,
  version: 3,
});

/** `flow.handoff` v4: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v3 do not move. */
export const handoffEntryV4 = defineEntry({
  ...handoffEntryV3,
  version: 4,
  props: { ...handoffEntryV3.props, caption: captionFieldV7(['pill', 'punch'], 'pill') },
});

export interface HandoffNode {
  label: string;
  icon: string;
}

export interface HandoffHop {
  to: HandoffSlot;
  say?: string;
  atWord?: number;
}

export interface HandoffMember {
  label: string;
  sub?: string;
  icon?: string;
  atWord?: number;
}

/** Props as the component receives them: the validator already applied the defaults. */
export interface HandoffProps {
  phase: HandoffPhase;
  overline?: string;
  patient: HandoffNode & { status?: string };
  parties: HandoffNode[];
  ticket: { text: string; at: HandoffSlot; reopenedLabel: string };
  hops: HandoffHop[];
  accelerate: number;
  settle: boolean;
  reopened?: { from: number; to: number };
  queue: { from: number; to: number };
  clock?: { from: string; to: string };
  fault?: { party: HandoffPartySlot; zoom: number; circleAtWord?: number };
  trace?: {
    device: string;
    target: string;
    newLabel: string;
    oldLabel: string;
    blamed: HandoffPartySlot;
    drawAtWord?: number;
    typeAtWord?: number;
    selectAtWord?: number;
  };
  fix?: { stamp: string; atWord?: number };
  merge?: { members: HandoffMember[]; ringAtWord?: number };
  close?: { logo: string; word: string; sub?: string; url?: string };
  tag?: string;
  caption: TemplateCaption;
  backdrop?: string;
  background: string;
}
