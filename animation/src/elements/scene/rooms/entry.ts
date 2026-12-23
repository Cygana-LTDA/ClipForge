import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/** Shots of a room: each one has its side, its distance and a slow move of its own. */
export const ROOM_SHOTS = ['door', 'walk', 'half', 'opposite', 'detail'] as const;
export type RoomShot = (typeof ROOM_SHOTS)[number];

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

interface RoomText {
  id: string;
  name: string;
  description: string;
  /** The brand whose room it is. */
  owner: string;
  /** Where the person stops, and the thing it shows, with the article of each. */
  place: string;
  thing: string;
  /** What each of the four parts is. */
  part: string;
  label: readonly [first: string, done: string];
}

/**
 * A room closed on four sides and filmed at the height of the eyes. A character comes in by the door, walks to its place and
 * shows a thing whose four parts get done; the shots cut on the words of the narration. All the rooms have the same props.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
const roomEntry = ({ id, name, description, owner, place, thing, part, label }: RoomText) => {
  const events = { arrive: `o personagem chega ${place}`, show: `ele mostra ${thing}`, start: `${part} 1 de 4 fica pronto`, end: `${part} 4 de 4 fica pronto e o nome muda` };
  return defineEntry({
    id,
    version: 1,
    name,
    description: `Sala fechada, filmada na altura dos olhos e de vários lados. ${description}`,
    category: 'scene',
    owner,
    durationRule: { kind: 'range', minFrames: 120, maxFrames: 900 },
    constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
    props: {
      person: { type: 'layerRef', required: true, label: 'Personagem', description: 'Id da camada do personagem (character.team), na mesma cena. A sala decide o caminho, o lugar, o tamanho e a sombra.' },
      label: { type: 'text', required: false, default: label[0], maxChars: 14, maxLines: 1, label: 'Nome no objeto' },
      doneLabel: { type: 'text', required: false, default: label[1], maxChars: 14, maxLines: 1, label: 'Nome no objeto no fim' },
      shots: {
        type: 'list',
        required: true,
        min: 1,
        max: 8,
        of: {
          type: 'object',
          fields: {
            atWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'A partir da palavra (índice)' },
            shot: { type: 'enum', required: true, values: [...ROOM_SHOTS], label: 'Tomada' },
          },
        },
        label: 'Tomadas',
        description: 'door: geral, com a porta; walk: de lado, andando; half: meio corpo; opposite: do outro lado da sala; detail: o objeto de perto, sem o personagem. A primeira vale desde o quadro 0.',
      },
      arriveAt: eventAt(events.arrive, 96),
      arriveAtWord: eventWord(events.arrive),
      showAt: eventAt(events.show, 130),
      showAtWord: eventWord(events.show),
      startAt: eventAt(events.start, 230),
      startAtWord: eventWord(events.start),
      endAt: eventAt(events.end, 270),
      endAtWord: eventWord(events.end),
    },
  });
};

export const teamRoomEntry = roomEntry({
  id: 'scene.team-room',
  name: 'Sala da equipe',
  description: 'O personagem entra pela porta, anda até a mesa, aponta a pasta do caso e fala com a câmera. Lotus Squad.',
  owner: 'lotus',
  place: 'à mesa',
  thing: 'a pasta, e a folha sai',
  part: 'o item',
  label: ['caso aberto', 'caso resolvido'],
});
export const supportRoomEntry = roomEntry({
  id: 'scene.support-room',
  name: 'Sala do suporte',
  description: 'O personagem entra pela porta, anda até a mesa e mostra o HD de backup ligado ao notebook. Pixel.',
  owner: 'pixel',
  place: 'à mesa',
  thing: 'o HD',
  part: 'o arquivo',
  label: ['sem teste', 'testado'],
});
export const serverRoomEntry = roomEntry({
  id: 'scene.server-room',
  name: 'Sala dos servidores',
  description: 'O personagem entra pela porta, anda até os racks e mostra o switch, com o cabo que alimenta o ponto da parede. AtomX.',
  owner: 'atomx',
  place: 'aos racks',
  thing: 'o switch',
  part: 'o ponto de rede',
  label: ['sem rede', 'rede no ar'],
});
/** v2: the label of the rack is only written where it can be read, not at the edge of the shot of the door. */
export const serverRoomEntryV2 = defineEntry({ ...serverRoomEntry, version: 2 });
/** v3: in the shot `detail` the rack begins below the title. */
export const serverRoomEntryV3 = defineEntry({ ...serverRoomEntryV2, version: 3 });
export const labRoomEntry = roomEntry({
  id: 'scene.lab-room',
  name: 'Sala do laboratório',
  description: 'O personagem entra pela porta, anda até a bancada e mostra o notebook aberto, com a peça que falta. Shiva Labs.',
  owner: 'shiva-labs',
  place: 'à bancada',
  thing: 'o notebook aberto',
  part: 'a peça',
  label: ['com defeito', 'consertado'],
});
export const receptionRoomEntry = roomEntry({
  id: 'scene.reception-room',
  name: 'Sala da recepção',
  description: 'O personagem entra pela porta, anda até o balcão, toca a campainha e mostra a agenda. IRISAC.',
  owner: 'irisac',
  place: 'ao balcão',
  thing: 'a campainha',
  part: 'o cliente',
  label: ['sem resposta', 'respondido'],
});
/** v2: the card with the name stays inside of the safe area in every shot. */
export const receptionRoomEntryV2 = defineEntry({ ...receptionRoomEntry, version: 2 });

export interface RoomProps {
  person: string;
  label: string;
  doneLabel: string;
  shots: readonly { atWord: number; shot: RoomShot }[];
  arriveAt: number;
  arriveAtWord?: number;
  showAt: number;
  showAtWord?: number;
  startAt: number;
  startAtWord?: number;
  endAt: number;
  endAtWord?: number;
}
