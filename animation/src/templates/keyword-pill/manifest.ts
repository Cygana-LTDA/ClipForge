import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { BACKGROUND_FIELD, BROLL_FIELD, captionField, captionFieldV5, captionFieldV7, type BackdropProps, type TemplateCaption } from '../shared/fields.ts';

/**
 * `keyword-pill.scene` v1 — "Pill na palavra-chave" (docs/index.html#animacao-catalogo,
 * template 4; reference charles.zhengg): a hook title at ~17–25% of the
 * height with a colored pill on the keyword, shown for 2–3 s and then dimmed
 * over the B-roll; a `pill` caption at 70–75%; the B-roll (image with Ken
 * Burns, or video frames pre-extracted by FFmpeg) behind everything.
 *
 * Timing: by narration words (`{ wordStart, wordEnd }`) or `durationFrames`
 * (a preview without narration; the caption is then empty). The hook frames
 * count from the start of the scene.
 */
export const keywordPillEntry = defineEntry({
  id: 'keyword-pill.scene',
  version: 1,
  name: 'Pill na palavra-chave',
  description: 'Título-gancho com pill colorido na palavra-chave (2–3 s) que escurece sobre o B-roll, legenda em pill a ~72% e B-roll de imagem ou vídeo.',
  category: 'keyword-pill',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 1800 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    hook: {
      type: 'object',
      required: false,
      label: 'Título-gancho',
      description: 'Sem ele, a cena é só B-roll com legenda (as cenas depois do gancho).',
      fields: {
        text: {
          type: 'richText',
          required: true,
          maxChars: 54,
          maxLines: 3,
          maxKeywords: 1,
          label: 'Texto',
          description: 'A palavra-chave vai entre [[ ]] (uma só, pode ter várias palavras): "Isso muda [[tudo]] no seu celular".',
        },
        y: { type: 'integer', required: false, default: 420, min: 200, max: 800, label: 'Centro vertical (px)', description: '420 é ~22%, dentro dos 17–25% das referências.' },
        size: { type: 'integer', required: false, min: 48, max: 140, label: 'Tamanho da fonte', description: 'Sem valor, decidido pelo comprimento do texto.' },
        pillColor: { type: 'color', required: false, default: 'accent', label: 'Cor do pill' },
        keywordColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto no pill' },
        textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do resto do texto' },
        showFrames: { type: 'integer', required: false, default: 75, min: 30, max: 150, label: 'Quadros em destaque', description: '60–90 quadros (2–3 s) nas referências; depois o título escurece.' },
        dimFrames: { type: 'integer', required: false, default: 12, min: 1, max: 60, label: 'Quadros do escurecimento' },
        dimTo: { type: 'integer', required: false, default: 40, min: 0, max: 100, label: 'Brilho final (%)', description: 'O título escurece (cores em direção ao preto, opacas) até esse brilho e fica sobre o B-roll; 0 o deixa preto.' },
      },
    },
    broll: BROLL_FIELD,
    caption: captionField(['pill', 'punch'], 'pill'),
    handle: { type: 'text', required: false, maxChars: 30, maxLines: 1, label: '@handle', description: 'Marca d\'água fixa, sem entrada.' },
    background: BACKGROUND_FIELD,
  },
});

export interface KeywordPillHook {
  text: string;
  y: number;
  size?: number;
  pillColor: string;
  keywordColor: string;
  textColor: string;
  showFrames: number;
  dimFrames: number;
  dimTo: number;
}

/** `keyword-pill.scene` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The frames of v1 do not move. */
export const keywordPillEntryV2 = defineEntry({
  ...keywordPillEntry,
  version: 2,
  props: {
    ...keywordPillEntry.props,
    caption: captionFieldV5(['pill', 'punch'], 'pill'),
  },
});

/** `keyword-pill.scene` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const keywordPillEntryV3 = defineEntry({
  ...keywordPillEntryV2,
  version: 3,
  props: { ...keywordPillEntryV2.props, caption: captionFieldV7(['pill', 'punch'], 'pill') },
});

/** `keyword-pill.scene` v4: the comma after the keyword stays against its pill, and a space that does not break holds two words. Without either, the pixels of v3. */
export const keywordPillEntryV4 = defineEntry({
  ...keywordPillEntryV3,
  version: 4,
});

export interface KeywordPillProps extends BackdropProps {
  hook?: KeywordPillHook;
  caption: TemplateCaption;
  handle?: string;
}
