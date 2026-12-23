import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const DESK_VIEWS = ['wide', 'left', 'right', 'screen'] as const;
const EVENTS = { plug: 'o cabo encaixa no HD', files: 'a tela mostra os arquivos', test: 'o teste começa', done: 'o arquivo abre e o HD fica conferido' } as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

/**
 * `scene.support-desk` v1: the support desk of Pixel in perspective. A drive is plugged to a notebook, a file is
 * tested and opens; the camera goes slowly from one view to another.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const supportDeskEntry = defineEntry({
  id: 'scene.support-desk',
  version: 1,
  name: 'Mesa do suporte',
  description: 'Mesa em perspectiva com HD, notebook, teclado e papéis. O cabo encaixa, um arquivo é testado e abre, enquanto a câmera se move devagar.',
  category: 'scene',
  owner: 'pixel',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, default: 'BACKUP', maxChars: 8, maxLines: 1, label: 'Etiqueta do HD' },
    cameraFrom: { type: 'enum', required: false, default: 'left', values: [...DESK_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'right', values: [...DESK_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    plugAt: eventAt(EVENTS.plug, 24),
    plugAtWord: eventWord(EVENTS.plug),
    filesAt: eventAt(EVENTS.files, 45),
    filesAtWord: eventWord(EVENTS.files),
    testAt: eventAt(EVENTS.test, 72),
    testAtWord: eventWord(EVENTS.test),
    doneAt: eventAt(EVENTS.done, 110),
    doneAtWord: eventWord(EVENTS.done),
  },
});

/**
 * `scene.support-desk` v2: v1 with a character standing on the desk (`person`), in front of the drive. The keyboard and
 * the mouse give their place to it, and the hand goes to the drive and to the screen on the words of the test. Without
 * a person it draws the same pixels as v1.
 */
export const supportDeskEntryV2 = defineEntry({
  ...supportDeskEntry,
  version: 2,
  description: 'Mesa em perspectiva com HD, notebook e papéis, e um personagem de pé no tampo. O cabo encaixa, um arquivo é testado e abre, enquanto a câmera se move devagar.',
  props: {
    ...supportDeskEntry.props,
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.client), na mesma cena. A mesa decide o lugar, o tamanho e a sombra.' },
  },
});

/**
 * `scene.support-desk` v3: v2 with the notepad and the pen lower on the desk, so the caption of a scene with a person goes
 * beside its waist (CAPTION_AT_WAIST) with nothing under it. Without a person it draws the same pixels as v1.
 */
export const supportDeskEntryV3 = defineEntry({ ...supportDeskEntryV2, version: 3 });

/**
 * `scene.support-desk` v4: v3 with the label of the drive across its whole top, read on a phone, and `area`: in an ad the
 * camera is farther and the drive and the notebook are whole inside AD_FREE_AREA.
 */
export const supportDeskEntryV4 = defineEntry({
  ...supportDeskEntryV3,
  version: 4,
  props: {
    ...supportDeskEntryV3.props,
    area: { type: 'enum', required: false, default: 'post', values: ['post', 'ad'], label: 'Uso', description: 'ad: HD, notebook e rosto dentro da área que nenhum aplicativo cobre em anúncio (x 120 a 780, y 288 a 1248).' },
  },
});

export interface SupportDeskPropsV2 extends SupportDeskProps {
  person?: string;
  /** From v4 on. */
  area?: 'post' | 'ad';
}

export interface SupportDeskProps {
  label: string;
  cameraFrom: (typeof DESK_VIEWS)[number];
  cameraTo: (typeof DESK_VIEWS)[number];
  plugAt: number;
  plugAtWord?: number;
  filesAt: number;
  filesAtWord?: number;
  testAt: number;
  testAtWord?: number;
  doneAt: number;
  doneAtWord?: number;
}
