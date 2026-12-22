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
