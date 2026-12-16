import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { ACTIONS, EXPRESSIONS, type ActionName, type Expression } from '../../../elements/character/rig/actions.ts';
import { LOOK_PRESET_NAMES, type LookPreset } from '../../../elements/character/rig/looks.ts';
import { captionField, type TemplateCaption } from '../../shared/fields.ts';

/**
 * `cast.counter` v1 — «Empurra-empurra» with characters (F6 character
 * prototype, Lotus Squad animation 01, scenes 01–05). A shop counter whose
 * system stopped: the owner behind the till, a queue that grows, and the
 * suppliers in front, passing the blame to each other (talk, point, shrug,
 * "format it"). Characters are the rig of `elements/character` (2.5D vector,
 * brand rim light); the set is a small 3D shop (wall, counter, till, printer,
 * router, clock) projected through a pinhole camera, so camera moves give real
 * perspective and parallax.
 *
 * One stage for the whole story, as in flow.handoff: every scene receives the
 * same cast (owner, parties, device) and picks its own beats (blame, queue,
 * clock, camera). Continuity across a hard cut is the author's job, with plain
 * values: `camera.from` of a scene = `camera.to` of the previous one, and the
 * same for `queue` and `clock`.
 *
 * Event timing: `…AtWord`/`untilWord` are ABSOLUTE transcript word indexes (the
 * temporal authority, AGENTS.md). A word outside the scene, or no narration (a
 * preview), falls back to a fixed fraction of the scene, so a beat is never
 * dropped. There are no frame props, hence no SCENE_FRAME_PROPS entry.
 *
 * A published version is immutable: a change of props, duration rule or of any
 * pixel of an existing frame needs `version: 2` next to this one
 * (references/new-template.md, "Versões").
 */

export const COUNTER_SLOTS = ['party1', 'party2', 'party3'] as const;
export type CounterSlot = (typeof COUNTER_SLOTS)[number];
export const COUNTER_TARGETS = ['party1', 'party2', 'party3', 'owner', 'device', 'none'] as const;
export type CounterTarget = (typeof COUNTER_TARGETS)[number];
export const COUNTER_SHOTS = ['wide', 'counter', 'party1', 'party2', 'party3', 'queue'] as const;
export type CounterShot = (typeof COUNTER_SHOTS)[number];
export const COUNTER_GESTURES = ['point', 'shrug', 'thumbs-up', 'talk'] as const;
export type CounterGesture = (typeof COUNTER_GESTURES)[number];

const WORD = { type: 'integer', required: false, min: 0, max: 99999 } as const;
const wordField = (label: string, description: string): PropSchema => ({ ...WORD, label, description });
const LOOK = (fallback: LookPreset): PropSchema => ({ type: 'enum', required: false, default: fallback, values: [...LOOK_PRESET_NAMES], label: 'Visual' });
const HHMM: PropSchema = { type: 'text', required: true, minChars: 5, maxChars: 5, maxLines: 1, label: 'HH:MM' };

export const counterEntry = defineEntry({
  id: 'cast.counter',
  version: 1,
  name: 'Balcão parado com personagens',
  description:
    'Personagens animados num balcão de loja em 3D: o dono com o caixa parado, a fila crescendo e os fornecedores jogando a culpa uns nos outros (fala, aponta, dá de ombros). Um palco só; cada cena escolhe a câmera e as falas.',
  category: 'cast',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  // alpha: false — the template paints the full-frame set (wall, floor).
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    overline: { type: 'text', required: false, maxChars: 24, maxLines: 1, label: 'Sobretítulo', description: 'Caixa alta espaçada com traço curto antes (ex.: CAIXA PAROU). Visível desde o quadro 0.' },
    owner: {
      type: 'object',
      required: false,
      default: {},
      label: 'Dono (atrás do balcão)',
      fields: {
        look: LOOK('owner'),
        label: { type: 'text', required: false, maxChars: 12, maxLines: 1, label: 'Rótulo', description: 'Sem rótulo, nada aparece sobre o dono.' },
        actions: {
          type: 'list',
          required: false,
          default: [],
          min: 0,
          max: 6,
          label: 'Ações',
          description: 'Cada ação começa numa palavra (ou na fração da cena, sem palavra) e dura até a próxima; o rosto acompanha quem fala.',
          of: {
            type: 'object',
            fields: {
              action: { type: 'enum', required: true, values: [...ACTIONS], label: 'Ação' },
              expression: { type: 'enum', required: false, values: [...EXPRESSIONS], label: 'Expressão' },
              atWord: wordField('Palavra (índice)', 'Sem palavra, começa no quadro 0.'),
            },
          },
        },
      },
    },
    device: {
      type: 'object',
      required: false,
      default: {},
      label: 'Caixa (PDV)',
      fields: {
        status: { type: 'text', required: false, default: 'PAROU', maxChars: 10, maxLines: 1, label: 'Tela', description: 'Texto da tela do caixa, em caixa alta.' },
      },
    },
    parties: {
      type: 'list',
      required: true,
      min: 2,
      max: 3,
      label: 'Fornecedores (na frente)',
      description: 'Na ordem party1, party2, party3: da esquerda para a direita.',
      of: {
        type: 'object',
        fields: {
          label: { type: 'text', required: true, maxChars: 10, maxLines: 1, label: 'Rótulo', description: 'Caixa alta automática.' },
          look: { type: 'enum', required: true, values: [...LOOK_PRESET_NAMES], label: 'Visual' },
        },
      },
    },
    enterAtWord: wordField('Fornecedores entram (palavra)', 'Os fornecedores surgem com um pulo nesta palavra; sem ela, já estão em cena.'),
    blame: {
      type: 'list',
      required: false,
      default: [],
      min: 0,
      max: 3,
      label: 'Falas',
      description: 'Quem fala (balão e boca nas palavras), o gesto e para quem aponta.',
      of: {
        type: 'object',
        fields: {
          from: { type: 'enum', required: true, values: [...COUNTER_SLOTS], label: 'Quem fala' },
          to: { type: 'enum', required: false, default: 'none', values: [...COUNTER_TARGETS], label: 'Para quem aponta / olha' },
          say: { type: 'text', required: false, maxChars: 22, maxLines: 1, label: 'Balão' },
          gesture: { type: 'enum', required: false, default: 'point', values: [...COUNTER_GESTURES], label: 'Gesto' },
          atWord: wordField('Começa (palavra)', 'Sem palavra, em 15% da cena.'),
          untilWord: wordField('Boca até (palavra)', 'Última palavra dita pelo personagem; sem ela, só o gesto.'),
        },
      },
    },
    chaos: {
      type: 'object',
      required: false,
      label: 'Todos apontam (ciclo)',
      description: 'Cada fornecedor aponta para o seguinte (o último para o primeiro), em ciclo.',
      fields: { atWord: wordField('Começa (palavra)', 'Sem palavra, no início da cena.') },
    },
    queue: {
      type: 'object',
      required: false,
      default: { from: 1, to: 1 },
      label: 'Fila',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 8, label: 'No início' },
        to: { type: 'integer', required: true, min: 0, max: 8, label: 'No fim', description: 'Quem chega entra andando pela direita, um de cada vez ao longo da cena.' },
      },
    },
    clock: {
      type: 'object',
      required: false,
      label: 'Relógio',
      fields: { from: HHMM, to: { ...HHMM, description: 'Avança minuto a minuto ao longo da cena (relógio de parede e mostrador).' } },
    },
    camera: {
      type: 'object',
      required: false,
      default: { from: 'wide', to: 'wide' },
      label: 'Câmera',
      description: 'Plano no início e no fim da cena; o movimento tem perspectiva e paralaxe reais.',
      fields: {
        from: { type: 'enum', required: true, values: [...COUNTER_SHOTS], label: 'Início' },
        to: { type: 'enum', required: true, values: [...COUNTER_SHOTS], label: 'Fim' },
      },
    },
    tag: { type: 'text', required: false, maxChars: 28, maxLines: 1, label: 'Aviso', description: 'Texto secundário em cinza perto da base (ex.: Situação ilustrativa).' },
    caption: captionField(['pill'], 'pill'),
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
  },
});

export interface CounterBlame {
  from: CounterSlot;
  to: CounterTarget;
  say?: string;
  gesture: CounterGesture;
  atWord?: number;
  untilWord?: number;
}

export interface CounterOwnerAction {
  action: ActionName;
  expression?: Expression;
  atWord?: number;
}

/** Props as the component receives them: the validator already applied the defaults. */
export interface CounterProps {
  overline?: string;
  owner: { look?: LookPreset; label?: string; actions?: CounterOwnerAction[] };
  device: { status?: string };
  parties: { label: string; look: LookPreset }[];
  enterAtWord?: number;
  blame: CounterBlame[];
  chaos?: { atWord?: number };
  queue: { from: number; to: number };
  clock?: { from: string; to: string };
  camera: { from: CounterShot; to: CounterShot };
  tag?: string;
  caption: TemplateCaption;
  background: string;
}
