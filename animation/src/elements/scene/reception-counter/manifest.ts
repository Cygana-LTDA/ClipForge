import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const COUNTER_VIEWS = ['wide', 'front', 'side', 'high'] as const;
const EVENTS = {
  gather: 'a primeira conversa chega à campainha',
  ticket: 'a senha sai do balcão',
  open: 'a placa vira',
  reply: 'o cliente e a equipe se falam',
} as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;
const short = (value: string, maxChars: number, label: string) => ({ type: 'text', required: false, default: value, maxChars, maxLines: 1, label }) as const;

/**
 * `scene.reception-counter` v1: the reception of IRISAC in perspective. Conversations come from both sides and meet on the
 * bell of a round counter, one part of it lower; a ticket comes out, the sign on the wall turns and two balloons answer each other.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const receptionCounterEntry = defineEntry({
  id: 'scene.reception-counter',
  version: 1,
  name: 'Balcão de atendimento',
  description: 'Balcão em curva, com uma parte mais baixa. Balões com os canais vêm dos dois lados e convergem na campainha, a senha sai, a placa vira e o cliente é respondido.',
  category: 'scene',
  owner: 'irisac',
  durationRule: { kind: 'range', minFrames: 60, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    channels: {
      type: 'list',
      required: true,
      min: 1,
      max: 4,
      of: {
        type: 'object',
        fields: {
          text: { type: 'text', required: true, maxChars: 10, maxLines: 1, label: 'Canal' },
          at: { type: 'integer', required: false, min: 0, max: 5390, label: 'Quadro em que o texto aparece' },
          atWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra em que o texto aparece (índice)' },
        },
      },
      label: 'Conversas',
      description: 'Da esquerda e da direita, uma de cada vez. A primeira já vem chegando no quadro 0.',
    },
    signBefore: short('fechado', 9, 'Placa no começo'),
    signAfter: short('aberto', 9, 'Placa depois de virar'),
    hello: short('oi!', 8, 'Fala do cliente'),
    answer: short('opa!', 8, 'Fala da equipe'),
    cameraFrom: { type: 'enum', required: false, default: 'side', values: [...COUNTER_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'front', values: [...COUNTER_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    gatherAt: eventAt(EVENTS.gather, 120),
    gatherAtWord: eventWord(EVENTS.gather),
    ticketAt: eventAt(EVENTS.ticket, 155),
    ticketAtWord: eventWord(EVENTS.ticket),
    openAt: eventAt(EVENTS.open, 180),
    openAtWord: eventWord(EVENTS.open),
    replyAt: eventAt(EVENTS.reply, 200),
    replyAtWord: eventWord(EVENTS.reply),
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.client), na mesma cena. O balcão decide o lugar, o tamanho e a sombra.' },
  },
});

export interface ReceptionCounterProps {
  channels: { text: string; at?: number; atWord?: number }[];
  signBefore: string;
  signAfter: string;
  hello: string;
  answer: string;
  cameraFrom: (typeof COUNTER_VIEWS)[number];
  cameraTo: (typeof COUNTER_VIEWS)[number];
  gatherAt: number;
  gatherAtWord?: number;
  ticketAt: number;
  ticketAtWord?: number;
  openAt: number;
  openAtWord?: number;
  replyAt: number;
  replyAtWord?: number;
  person?: string;
}
