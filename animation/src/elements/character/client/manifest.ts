import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { SPEECH_LANGS, type ClientMood, type Line, type SpeechLang } from './timeline.ts';

/** Only pixel art stays: the others were withdrawn on 23/12/2026, and a document with one of them is refused (catalog/retired.ts). */
export const CLIENTS = ['pixel-person'] as const;
export type ClientName = (typeof CLIENTS)[number];
/** Talking is not asked for: it comes from the words. */
const MOODS = ['worried', 'listening', 'relieved'] as const;

/** Floor below the feet and head at 1160 px: the place of the character in docs/planos/identidade-animacao-lotus.md. */
export const CLIENT_PLACE = { x: 610, y: 1760, height: 1160 } as const;

/**
 * `character.client`: a client in pixel art, drawn on a canvas as a flat figure that faces the camera. It talks during the
 * words it says, and only then.
 *
 * v1 and v2 draw the same. v3 says the language of the speech, so the mouth opens once in «fine» or «make».
 */
export const clientEntry = defineEntry({
  id: 'character.client',
  version: 1,
  name: 'Cliente em pixel art',
  description:
    'Pessoa em pixel art, em cadeira de rodas: preocupada, falando, ouvindo ou aliviada. A boca e a mão seguem as palavras da narração.',
  category: 'character',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    who: { type: 'enum', required: true, values: [...CLIENTS], label: 'Quem', description: 'pixel-person: pessoa de pixel, em cadeira de rodas.' },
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
    height: { type: 'integer', required: false, default: CLIENT_PLACE.height, min: 400, max: 1400, label: 'Altura', description: 'Do lugar do personagem; a figura ocupa cerca de 70% dela.' },
    faces: { type: 'enum', required: false, default: 'right', values: ['right', 'left'], label: 'Virado para' },
    graphite: { type: 'boolean', required: false, default: false, label: 'Vermelho vira grafite', description: 'Sem efeito na pixel-person, que não tem partes vermelhas grandes.' },
    rim: { type: 'color', required: false, label: 'Luz de borda', description: 'Sem cor, não há luz de borda.' },
    shadow: { type: 'boolean', required: false, default: true, label: 'Sombra no chão' },
  },
});

export const clientEntryV2 = defineEntry({ ...clientEntry, version: 2 });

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
