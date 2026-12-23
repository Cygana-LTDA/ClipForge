import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { SPEECH_LANGS, type ClientMood, type Line, type SpeechLang } from './timeline.ts';

export const CLIENTS = ['gecko', 'pen-sketch', 'pixel-person', 'armadillo', 'multimeter', 'fuzzy', 'anteater', 'penguin'] as const;
export type ClientName = (typeof CLIENTS)[number];
/** Who v1 still offers: its armadillo looked like Fuleco and was withdrawn, so a document with it is refused, not redrawn. */
const CLIENTS_V1 = CLIENTS.filter((who) => who !== 'armadillo');
/** Talking is not asked for: it comes from the words. */
const MOODS = ['worried', 'listening', 'relieved'] as const;

/** Floor below the feet and head at 1160 px: the place of the character in docs/identidade-animacao-lotus.md. */
export const CLIENT_PLACE = { x: 610, y: 1760, height: 1160 } as const;

/** The penguin is Tux: every piece with it carries this in its description (lint/credits.ts reminds it). */
export const PENGUIN_CREDIT = 'Tux, por Larry Ewing e The GIMP';

/**
 * `character.client`: one of eight clients of the group, drawn on a canvas as a flat figure that faces the camera.
 * Each one keeps its own style, line and rhythm on purpose. It talks during the words it says, and only then.
 *
 * v1 has seven of them and v2 has the eight, with the armadillo in its new drawing. v3 says the language of the speech, so
 * the mouth opens once in «fine» or «make». Everything else is the same.
 */
export const clientEntry = defineEntry({
  id: 'character.client',
  version: 1,
  name: 'Cliente (turma)',
  description:
    'Um de sete clientes desenhados, cada um no seu estilo: preocupado, falando, ouvindo ou aliviado. A boca e a mão seguem as palavras da narração. O pinguim exige o crédito «Tux, por Larry Ewing e The GIMP» na descrição da peça.',
  category: 'character',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    who: { type: 'enum', required: true, values: CLIENTS_V1, label: 'Quem', description: 'gecko: lagartixa; pen-sketch: pessoa a caneta; pixel-person: pessoa de pixel, em cadeira de rodas; multimeter: multímetro; fuzzy: bicho de fios; anteater: tamanduá de xilogravura; penguin: pinguim do Linux.' },
    mood: { type: 'enum', required: false, default: 'worried', values: [...MOODS], label: 'Como começa' },
    lines: {
      type: 'list',
      required: false,
      min: 1,
      max: 12,
      of: {
        type: 'object',
        fields: {
          fromWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'Primeira palavra (índice)' },
          toWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'Última palavra (índice)' },
        },
      },
      label: 'Falas',
      description: 'Trechos da narração que este personagem diz.',
    },
    moods: {
      type: 'list',
      required: false,
      min: 1,
      max: 8,
      of: {
        type: 'object',
        fields: {
          atWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'A partir da palavra (índice)' },
          mood: { type: 'enum', required: true, values: [...MOODS], label: 'Como fica' },
        },
      },
      label: 'Trocas de estado',
      description: 'Uma fala tem prioridade; depois dela vale o estado daquele momento.',
    },
    x: { type: 'integer', required: false, default: CLIENT_PLACE.x, min: 200, max: 880, label: 'Centro (x)', description: 'Dentro de uma cena em perspectiva, a cena decide lugar e tamanho.' },
    y: { type: 'integer', required: false, default: CLIENT_PLACE.y, min: 700, max: 2000, label: 'Chão (y)' },
    height: { type: 'integer', required: false, default: CLIENT_PLACE.height, min: 400, max: 1400, label: 'Altura', description: 'Do personagem mais alto; os outros mantêm a proporção entre eles.' },
    faces: { type: 'enum', required: false, default: 'right', values: ['right', 'left'], label: 'Virado para' },
    graphite: { type: 'boolean', required: false, default: false, label: 'Vermelho vira grafite', description: 'Para fundo vermelho: troca as partes vermelhas grandes, senão a silhueta some.' },
    rim: { type: 'color', required: false, label: 'Luz de borda', description: 'Sem cor, não há luz de borda.' },
    shadow: { type: 'boolean', required: false, default: true, label: 'Sombra no chão' },
  },
});

export const clientEntryV2 = defineEntry({
  ...clientEntry,
  version: 2,
  description: clientEntry.description.replace('Um de sete', 'Um dos oito'),
  props: {
    ...clientEntry.props,
    who: { type: 'enum', required: true, values: [...CLIENTS], label: 'Quem', description: 'gecko: lagartixa; pen-sketch: pessoa a caneta; pixel-person: pessoa de pixel, em cadeira de rodas; armadillo: tatu de massinha, de casco grafite; multimeter: multímetro; fuzzy: bicho de fios; anteater: tamanduá de xilogravura; penguin: pinguim do Linux.' },
  },
});

export const clientEntryV3 = defineEntry({
  ...clientEntryV2,
  version: 3,
  props: {
    ...clientEntryV2.props,
    lang: { type: 'enum', required: true, values: [...SPEECH_LANGS], label: 'Idioma da fala', description: 'O da narração. A boca abre uma vez por sílaba, contada nesse idioma.' },
  },
});

export interface ClientProps {
  who: ClientName;
  mood: Exclude<ClientMood, 'talking'>;
  lines?: { fromWord: number; toWord: number }[];
  moods?: { atWord: number; mood: Exclude<ClientMood, 'talking'> }[];
  x: number;
  y: number;
  height: number;
  faces: 'right' | 'left';
  /** From v3 on. */
  lang?: SpeechLang;
  graphite: boolean;
  rim?: string;
  shadow: boolean;
}
export const linesOf = (props: Pick<ClientProps, 'lines'>): Line[] => (props.lines ?? []).map(({ fromWord, toWord }) => ({ from: fromWord, to: toWord }));
