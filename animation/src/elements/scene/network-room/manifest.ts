import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const ROOM_VIEWS = ['wide', 'outlet', 'rack', 'side'] as const;
const EVENTS = {
  plug: 'o plugue encaixa na tomada',
  link: 'as luzes do switch acendem',
  signal: 'o sinal entra no cabo',
  done: 'o sinal chega e a tomada fica ligada',
  tag: 'o ponto ganha a etiqueta com o nome',
} as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

/**
 * `scene.network-room` v1: the server room of AtomX in perspective. A cable goes up from the rack by a way with 45° elbows,
 * its plug enters an outlet, and the signal runs from the switch to the point; the camera goes slowly from one view to another.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const networkRoomEntry = defineEntry({
  id: 'scene.network-room',
  version: 1,
  name: 'Sala técnica',
  description: 'Sala em perspectiva com rack, patch panel, switch, tomada e bobina. O cabo sobe com cotovelos, encaixa, e o sinal corre do switch até a tomada.',
  category: 'scene',
  owner: 'atomx',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, default: 'MESA 04', maxChars: 9, maxLines: 1, label: 'Etiqueta do ponto' },
    cameraFrom: { type: 'enum', required: false, default: 'side', values: [...ROOM_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'outlet', values: [...ROOM_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    plugAt: eventAt(EVENTS.plug, 40),
    plugAtWord: eventWord(EVENTS.plug),
    linkAt: eventAt(EVENTS.link, 60),
    linkAtWord: eventWord(EVENTS.link),
    signalAt: eventAt(EVENTS.signal, 80),
    signalAtWord: eventWord(EVENTS.signal),
    doneAt: eventAt(EVENTS.done, 125),
    doneAtWord: eventWord(EVENTS.done),
    tagAt: eventAt(EVENTS.tag, 160),
    tagAtWord: eventWord(EVENTS.tag),
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.client), na mesma cena. A sala decide o lugar, o tamanho e a sombra.' },
  },
});

export interface NetworkRoomProps {
  label: string;
  cameraFrom: (typeof ROOM_VIEWS)[number];
  cameraTo: (typeof ROOM_VIEWS)[number];
  plugAt: number;
  plugAtWord?: number;
  linkAt: number;
  linkAtWord?: number;
  signalAt: number;
  signalAtWord?: number;
  doneAt: number;
  doneAtWord?: number;
  tagAt: number;
  tagAtWord?: number;
  person?: string;
}
