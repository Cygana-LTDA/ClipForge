import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const MEETING_VIEWS = ['wide', 'left', 'right', 'near'] as const;
const EVENTS = {
  gather: 'os quatro objetos deslizam para perto do centro',
  case: 'a pasta do caso pousa no centro',
  owner: 'a peça vermelha pousa na pasta e a borda da mesa acende',
  start: 'a folha sai da pasta e o primeiro dos quatro itens é marcado',
  end: 'o último item é marcado e o nome na pasta muda',
} as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

/**
 * `scene.meeting-table` v1: the meeting table of the Lotus Squad in perspective. Four leaves open around a black
 * diamond, one for each arm, and an object of each arm comes from the border; they gather around one case.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const meetingTableEntry = defineEntry({
  id: 'scene.meeting-table',
  version: 1,
  name: 'Mesa de encontro',
  description: 'Mesa em losango vista do alto. Quatro abas se abrem, uma por braço (Pixel, AtomX, Cygana e Shiva Labs), cada uma com um objeto; os objetos se juntam, a pasta do caso pousa no centro, recebe a peça vermelha e mostra os quatro itens marcados, já com o nome do fim.',
  category: 'scene',
  owner: 'lotus',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, default: 'caso aberto', maxChars: 14, maxLines: 1, label: 'Nome na pasta' },
    doneLabel: { type: 'text', required: false, default: 'caso resolvido', maxChars: 14, maxLines: 1, label: 'Nome na pasta no fim', description: 'Entra quando o último item é marcado. Igual ao primeiro, o nome não muda.' },
    cameraFrom: { type: 'enum', required: false, default: 'left', values: [...MEETING_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'right', values: [...MEETING_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    openAt: { type: 'integer', required: false, default: 2, min: 0, max: 5390, label: 'Quadro em que a primeira aba está aberta' },
    openEvery: { type: 'integer', required: false, default: 22, min: 0, max: 300, label: 'Quadros entre uma aba e outra' },
    openAtWords: {
      type: 'list',
      required: false,
      min: 4,
      max: 4,
      of: { type: 'integer', min: 0, max: 99999 },
      label: 'Palavras em que as abas se abrem (índices)',
      description: 'Quatro índices da transcrição, na ordem Pixel, AtomX, Cygana e Shiva Labs; valem no lugar dos quadros.',
    },
    gatherAt: eventAt(EVENTS.gather, 100),
    gatherAtWord: eventWord(EVENTS.gather),
    caseAt: eventAt(EVENTS.case, 122),
    caseAtWord: eventWord(EVENTS.case),
    ownerAt: eventAt(EVENTS.owner, 160),
    ownerAtWord: eventWord(EVENTS.owner),
    startAt: eventAt(EVENTS.start, 200),
    startAtWord: eventWord(EVENTS.start),
    endAt: eventAt(EVENTS.end, 224),
    endAtWord: eventWord(EVENTS.end),
  },
});

/**
 * `scene.meeting-table` v2: v1 with a character standing on the floor (`person`), in front of the left corner of the
 * table. Its hand goes to the folder and to the list. Without a person it draws the same pixels as v1.
 */
export const meetingTableEntryV2 = defineEntry({
  ...meetingTableEntry,
  version: 2,
  props: {
    ...meetingTableEntry.props,
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.client), na mesma cena. A mesa decide o lugar, o tamanho e a sombra.' },
  },
});

export interface MeetingTablePropsV2 extends MeetingTableProps {
  person?: string;
}

export interface MeetingTableProps {
  label: string;
  doneLabel: string;
  cameraFrom: (typeof MEETING_VIEWS)[number];
  cameraTo: (typeof MEETING_VIEWS)[number];
  openAt: number;
  openEvery: number;
  openAtWords?: readonly number[];
  gatherAt: number;
  gatherAtWord?: number;
  caseAt: number;
  caseAtWord?: number;
  ownerAt: number;
  ownerAtWord?: number;
  startAt: number;
  startAtWord?: number;
  endAt: number;
  endAtWord?: number;
}
