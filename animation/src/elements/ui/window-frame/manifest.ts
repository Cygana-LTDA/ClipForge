import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';

export const WINDOW_BARS = ['title', 'browser', 'none'] as const;

/**
 * `ui.window-frame` v1: a desktop window or browser around another layer of the scene, entering with
 * the brand's gesture. Corner, surface and border are the brand's cards.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const windowFrameEntry = defineEntry({
  id: 'ui.window-frame',
  version: 1,
  name: 'Janela',
  description: 'Moldura de janela ou navegador em volta de outra camada da cena, que aparece recortada dentro dela. Entra com o gesto da marca.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 10, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    content: layerRefField('Camada dentro da janela'),
    x: { type: 'integer', required: false, default: 70, min: 0, max: 900, label: 'Esquerda (px)' },
    y: { type: 'integer', required: false, default: 520, min: 0, max: 1700, label: 'Topo (px)' },
    width: { type: 'integer', required: false, default: 810, min: 180, max: 1080, label: 'Largura (px)' },
    height: { type: 'integer', required: false, default: 640, min: 180, max: 1920, label: 'Altura (px)' },
    bar: { type: 'enum', required: false, default: 'title', values: [...WINDOW_BARS], label: 'Barra', description: '`browser` põe o texto num campo de endereço.' },
    title: { type: 'text', required: false, maxChars: 32, maxLines: 1, label: 'Título ou endereço' },
    index: { type: 'integer', required: false, default: 0, min: 0, max: 5, label: 'Posição no grupo' },
    count: { type: 'integer', required: false, default: 1, min: 1, max: 6, label: 'Janelas no grupo' },
    exit: { type: 'boolean', required: false, default: false, label: 'Sai com o gesto no fim da camada' },
  },
});

export interface WindowFrameProps {
  content: string;
  x: number;
  y: number;
  width: number;
  height: number;
  bar: (typeof WINDOW_BARS)[number];
  title?: string;
  index: number;
  count: number;
  exit: boolean;
}
