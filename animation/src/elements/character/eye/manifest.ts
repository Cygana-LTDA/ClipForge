import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { POSE_NAMES, type PoseName } from './drawing.ts';

const POSE_LIST = 'neutral: neutro; listening: escuta; explaining: explica; pointing: aponta; doubt: dúvida; discovery: descoberta; satisfied: satisfeito; drawing: concentrado; tired: cansado.';
const word = (label: string) => ({ type: 'integer', required: true, min: 0, max: 99999, label }) as const;

/**
 * `character.eye` v1: the eye of Cygana, only the lines of the symbol and two arms, floating over its shadow. It has no
 * mouth: when it talks the ring grows and the hands move. Cygana's own character, not a client of the group.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const eyeEntry = defineEntry({
  id: 'character.eye',
  version: 1,
  name: 'Olho da Cygana',
  description: 'O personagem da Cygana: o olho do símbolo só em linhas, vazado, com dois braços e sem pernas. Flutua, pisca, reage por poses e fala com o anel, a pálpebra e as mãos.',
  category: 'character',
  owner: 'cygana',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    pose: { type: 'enum', required: false, default: 'neutral', values: [...POSE_NAMES], label: 'Como começa', description: POSE_LIST },
    lines: {
      type: 'list',
      required: false,
      min: 1,
      max: 12,
      of: {
        type: 'object',
        fields: {
          fromWord: word('Primeira palavra (índice)'),
          toWord: word('Última palavra (índice)'),
          pose: { type: 'enum', required: false, values: [...POSE_NAMES], label: 'Pose da fala', description: 'Sem ela, vale a pose do momento.' },
        },
      },
      label: 'Falas',
      description: 'Trechos da narração que o olho diz.',
    },
    poses: {
      type: 'list',
      required: false,
      min: 1,
      max: 16,
      of: { type: 'object', fields: { atWord: word('A partir da palavra (índice)'), pose: { type: 'enum', required: true, values: [...POSE_NAMES], label: 'Como fica' } } },
      label: 'Trocas de pose',
      description: 'A pose escrita numa fala tem prioridade; depois dela vale a daquele momento.',
    },
    x: { type: 'integer', required: false, default: 540, min: 200, max: 880, label: 'Centro (x)', description: 'Dentro de uma cena em perspectiva, a cena decide lugar e tamanho.' },
    y: { type: 'integer', required: false, default: 1560, min: 500, max: 1900, label: 'Chão (y)' },
    height: { type: 'integer', required: false, default: 480, min: 200, max: 700, label: 'Altura', description: 'Do chão ao topo dos cílios. Com os braços abertos, a largura é perto do dobro.' },
    faces: { type: 'enum', required: false, default: 'right', values: ['right', 'left'], label: 'Virado para' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor da linha' },
    rim: { type: 'color', required: false, label: 'Luz de borda', description: 'Para fundo escuro, onde o vermelho perde contraste. Sem cor, não há borda.' },
    shadow: { type: 'boolean', required: false, default: true, label: 'Sombra no chão' },
  },
});

export interface EyeProps {
  pose: PoseName;
  lines?: { fromWord: number; toWord: number; pose?: PoseName }[];
  poses?: { atWord: number; pose: PoseName }[];
  x: number;
  y: number;
  height: number;
  faces: 'right' | 'left';
  color: string;
  rim?: string;
  shadow: boolean;
}
