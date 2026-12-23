import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { SPEECH_LANGS, type Line, type SpeechLang } from '../client/timeline.ts';
import type { TeamMood } from './look.ts';

export const MEMBERS = ['lotus', 'pixel', 'atomx', 'shiva', 'irisac', 'lotus-crew', 'shiva-chemist', 'lotus-mason'] as const;
export type MemberName = (typeof MEMBERS)[number];
/** Talking is not asked for: it comes from the words. */
export const TEAM_MOODS = ['neutral', 'smile', 'doubt', 'discovery', 'focused', 'listening'] as const satisfies readonly Exclude<TeamMood, 'talking'>[];
type AskedMood = (typeof TEAM_MOODS)[number];

/** Floor below the feet and head at 1160 px: the place of the character in docs/identidade-animacao-lotus.md. */
export const TEAM_PLACE = { x: 610, y: 1760, height: 1160 } as const;

/**
 * `character.team` v1: the main character of each brand, one more of the crew and changes of clothes, in the same place of a scene as `character.client`. The figure is
 * made of volumes that turn, so it faces both sides without being mirrored.
 */
export const teamEntry = defineEntry({
  id: 'character.team',
  version: 1,
  name: 'Personagem principal',
  description: 'O personagem principal de cada marca: neutro, sorriso, dúvida, descoberta, concentrado, ouvindo ou falando. A boca e a mão seguem as palavras da narração.',
  category: 'character',
  owner: 'lotus',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    who: { type: 'enum', required: true, values: [...MEMBERS], label: 'De que marca', description: 'lotus: Lotus Squad; pixel: Pixel; atomx: AtomX; shiva: Shiva Labs; irisac: IRISAC; lotus-crew: equipe da Lotus Squad; shiva-chemist: o da Shiva Labs, de químico; lotus-mason: o da Lotus Squad, de maçom.' },
    mood: { type: 'enum', required: false, default: 'neutral', values: [...TEAM_MOODS], label: 'Como começa' },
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
          mood: { type: 'enum', required: true, values: [...TEAM_MOODS], label: 'Como fica' },
        },
      },
      label: 'Trocas de estado',
      description: 'Uma fala tem prioridade; depois dela vale o estado daquele momento.',
    },
    x: { type: 'integer', required: false, default: TEAM_PLACE.x, min: 200, max: 880, label: 'Centro (x)', description: 'Dentro de uma cena em perspectiva, a cena decide lugar e tamanho.' },
    y: { type: 'integer', required: false, default: TEAM_PLACE.y, min: 700, max: 2000, label: 'Chão (y)' },
    height: { type: 'integer', required: false, default: TEAM_PLACE.height, min: 400, max: 1400, label: 'Altura', description: 'Do personagem mais alto; os outros mantêm a proporção entre eles.' },
    faces: { type: 'enum', required: false, default: 'right', values: ['right', 'left'], label: 'Virado para' },
    tool: { type: 'boolean', required: false, default: false, label: 'Ferramenta na mão', description: 'Para quando a cena não tem o objeto dele.' },
    light: { type: 'enum', required: false, default: 'left', values: ['left', 'right'], label: 'Luz', description: 'Nas cenas em perspectiva ela vem da esquerda.' },
    rim: { type: 'color', required: false, label: 'Luz de borda', description: 'Sem cor, não há luz de borda.' },
    shadow: { type: 'boolean', required: false, default: true, label: 'Sombra no chão' },
  },
});

/** v2 says the language of the speech, so the mouth opens once in «fine» or «make»; the drawing is the same. */
export const teamEntryV2 = defineEntry({
  ...teamEntry,
  version: 2,
  props: {
    ...teamEntry.props,
    lang: { type: 'enum', required: true, values: [...SPEECH_LANGS], label: 'Idioma da fala', description: 'O da narração. A boca abre uma vez por sílaba, contada nesse idioma.' },
  },
});

export interface TeamProps {
  who: MemberName;
  mood: AskedMood;
  lines?: { fromWord: number; toWord: number }[];
  moods?: { atWord: number; mood: AskedMood }[];
  x: number;
  y: number;
  height: number;
  faces: 'right' | 'left';
  /** From v2 on. */
  lang?: SpeechLang;
  tool: boolean;
  light: 'left' | 'right';
  rim?: string;
  shadow: boolean;
}
export const linesOf = (props: Pick<TeamProps, 'lines'>): Line[] => (props.lines ?? []).map(({ fromWord, toWord }) => ({ from: fromWord, to: toWord }));
