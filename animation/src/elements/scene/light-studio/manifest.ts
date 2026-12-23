import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const STUDIO_VIEWS = ['wide', 'near', 'left', 'right'] as const;
const EVENTS = {
  draw: 'o rascunho começa a se desenhar',
  ready: 'a luz abre e a janela aparece pronta',
  phone: 'a luz chega ao celular e ao resto do palco',
  click: 'o cursor aperta o botão',
  note: 'o recado cola na janela',
} as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

/**
 * `scene.light-studio` v1: the studio of Cygana in perspective. In the dark the screens are plans in dashes, drawn in
 * front of who watches; where the circle of light is they are ready. The light opens, the button is pressed and a note sticks to the window.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const lightStudioEntry = defineEntry({
  id: 'scene.light-studio',
  version: 1,
  name: 'Estúdio de luz',
  description: 'Palco escuro em perspectiva com uma janela e um celular tracejados. Um círculo de luz de borda dura mostra a tela pronta por cima, o cursor aperta o botão e um recado cola na janela.',
  category: 'scene',
  owner: 'cygana',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, default: 'AJUSTE', maxChars: 10, maxLines: 1, label: 'Texto do recado' },
    cameraFrom: { type: 'enum', required: false, default: 'left', values: [...STUDIO_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'near', values: [...STUDIO_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    drawAt: eventAt(EVENTS.draw, 12),
    drawAtWord: eventWord(EVENTS.draw),
    readyAt: eventAt(EVENTS.ready, 40),
    readyAtWord: eventWord(EVENTS.ready),
    phoneAt: eventAt(EVENTS.phone, 90),
    phoneAtWord: eventWord(EVENTS.phone),
    clickAt: eventAt(EVENTS.click, 130),
    clickAtWord: eventWord(EVENTS.click),
    noteAt: eventAt(EVENTS.note, 180),
    noteAtWord: eventWord(EVENTS.note),
  },
});

/**
 * `scene.light-studio` v2: v1 with a character over the floor (`person`), made for the eye of Cygana (`character.eye`).
 * Its hand takes the note from a pad on the floor and sticks it on the window. The plan goes below the caption. Without a
 * person it draws the same pixels as v1.
 */
export const lightStudioEntryV2 = defineEntry({
  ...lightStudioEntry,
  version: 2,
  description: 'Palco escuro em perspectiva com uma janela e um celular tracejados. Um círculo de luz de borda dura mostra a tela pronta por cima, o cursor aperta o botão e um recado cola na janela. Com personagem, é ele que pega o recado e cola.',
  props: {
    ...lightStudioEntry.props,
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.eye), na mesma cena. O estúdio decide o lugar, o tamanho e a sombra.' },
  },
});

/** `scene.light-studio` v3: v2 with the pad of notes inside the strict margin of the lint. Without a person it draws the same pixels as v1. */
export const lightStudioEntryV3 = defineEntry({ ...lightStudioEntryV2, version: 3 });

export interface LightStudioPropsV2 extends LightStudioProps {
  person?: string;
}

export interface LightStudioProps {
  label: string;
  cameraFrom: (typeof STUDIO_VIEWS)[number];
  cameraTo: (typeof STUDIO_VIEWS)[number];
  drawAt: number;
  drawAtWord?: number;
  readyAt: number;
  readyAtWord?: number;
  phoneAt: number;
  phoneAtWord?: number;
  clickAt: number;
  clickAtWord?: number;
  noteAt: number;
  noteAtWord?: number;
}
