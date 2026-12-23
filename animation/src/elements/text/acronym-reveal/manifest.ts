import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';

/**
 * `text.acronym-reveal` v1: the acronym, whole and large from frame 0; its letters then go to the start of one
 * line each and a stroke links every letter to what it stands for (AtomX, CFTV).
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const acronymRevealEntry = defineEntry({
  id: 'text.acronym-reveal',
  version: 1,
  name: 'Sigla por extenso',
  description: 'A sigla grande abre em linhas: cada letra desce para a sua, e um traço a liga à palavra que ela abrevia.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    items: {
      type: 'list',
      required: true,
      min: 2,
      max: 6,
      label: 'Letras e palavras',
      of: {
        type: 'object',
        fields: {
          letter: { type: 'text', required: true, maxChars: 2, maxLines: 1, label: 'Letra' },
          word: { type: 'text', required: true, maxChars: 18, maxLines: 1, label: 'Por extenso' },
        },
      },
    },
    openAt: { type: 'integer', required: false, default: 30, min: 0, max: 800, label: 'Quadro em que a sigla abre' },
    frames: { type: 'integer', required: false, default: 20, min: 6, max: 60, label: 'Quadros até as letras chegarem' },
    cueWords: cueWordsField(6, 'palavra por extenso'),
    y: { type: 'integer', required: false, default: 760, min: 400, max: 1200, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 160, min: 80, max: 200, label: 'Tamanho da sigla (px)' },
  },
});

export interface AcronymRevealProps {
  items: { letter: string; word: string }[];
  openAt: number;
  frames: number;
  cueWords?: number[];
  y: number;
  size: number;
}
