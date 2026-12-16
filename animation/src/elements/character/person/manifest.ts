import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { ACTIONS, EXPRESSIONS, type ActionName, type Expression } from '../rig/actions.ts';
import { LOOK_PRESET_NAMES, type LookPreset } from '../rig/looks.ts';

/**
 * `character.person` v1 — one animated person (F6 character prototype): a
 * rigged 2.5D vector character (rig/*) standing on a floor line, with an
 * action timeline (talk, point, shrug, facepalm, phone, walk…), the always-on
 * "alive" layer (breathing, sway, blinking), lip flap on narration words and a
 * walk-in entrance. A template that stages several people (cast.counter) uses
 * the same rig directly; this layer is for one person over any scene.
 *
 * Frame props (`actions[].from`, `enterFrames`) count from the LAYER start, like
 * the reaction mascot's pose changes. `speech` names transcript word indexes
 * (the temporal authority); without narration the mouth stays closed.
 *
 * A published version is immutable: a change of props, duration rule or of any
 * pixel of an existing frame (looks, actions, lighting are pixels) needs
 * `version: 2` next to this one (references/new-template.md, "Versões").
 */
export const personEntry = defineEntry({
  id: 'character.person',
  version: 1,
  name: 'Personagem (pessoa animada)',
  description:
    'Uma pessoa animada em 2.5D (vetor com luz de recorte da marca): respira, pisca, gesticula, aponta, dá de ombros, fala no telefone, entra andando e mexe a boca nas palavras da narração.',
  category: 'character',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: true — it draws only the person and its contact shadow, never a full-frame background, so it can go over
  // video in the overlay mode (references/overlay.md).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    look: { type: 'enum', required: false, default: 'owner', values: [...LOOK_PRESET_NAMES], label: 'Visual', description: 'Roupa, cabelo e acessórios (predefinidos; roupas nas cores da marca).' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Posição x dos pés (px)' },
    y: { type: 'integer', required: false, default: 1300, min: 200, max: 1920, label: 'Linha do chão (px)', description: 'Onde ficam os pés.' },
    height: { type: 'integer', required: false, default: 760, min: 160, max: 1500, label: 'Altura (px)' },
    facing: { type: 'enum', required: false, default: 'right', values: ['right', 'left'], label: 'Virado para' },
    enter: { type: 'enum', required: false, default: 'none', values: ['none', 'walk-left', 'walk-right'], label: 'Entrada', description: 'walk-left: entra andando pela esquerda; walk-right: pela direita.' },
    enterFrames: { type: 'integer', required: false, default: 36, min: 6, max: 300, label: 'Duração da entrada (quadros)' },
    actions: {
      type: 'list',
      required: false,
      default: [],
      min: 0,
      max: 24,
      label: 'Ações',
      description: 'Cada ação começa num quadro (relativo à camada) e dura até a próxima; antes da primeira, parado respirando.',
      of: {
        type: 'object',
        fields: {
          from: { type: 'integer', required: true, min: 0, max: 5400, label: 'A partir do quadro' },
          action: { type: 'enum', required: true, values: [...ACTIONS], label: 'Ação' },
          expression: { type: 'enum', required: false, values: [...EXPRESSIONS], label: 'Expressão' },
          turn: { type: 'number', required: false, min: -1, max: 1, label: 'Giro da cabeça', description: '−1 olha para trás, 1 olha à frente (perfil).' },
        },
      },
    },
    speech: {
      type: 'object',
      required: false,
      label: 'Fala (boca)',
      description: 'A boca mexe nas palavras da narração deste intervalo de índices (transcrição).',
      fields: {
        fromWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'Primeira palavra (índice)' },
        toWord: { type: 'integer', required: true, min: 0, max: 99999, label: 'Última palavra (índice)' },
      },
    },
    rim: { type: 'color', required: false, default: 'accent', label: 'Luz de recorte', description: 'Cor da borda iluminada à direita (token da marca).' },
  },
});

export interface PersonAction {
  from: number;
  action: ActionName;
  expression?: Expression;
  turn?: number;
}

/** Props as the component receives them: the validator already applied the defaults. */
export interface PersonProps {
  look: LookPreset;
  x: number;
  y: number;
  height: number;
  facing: 'right' | 'left';
  enter: 'none' | 'walk-left' | 'walk-right';
  enterFrames: number;
  actions: PersonAction[];
  speech?: { fromWord: number; toWord: number };
  rim: string;
}
