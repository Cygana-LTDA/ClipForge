import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import type { TrackValue } from '../../shared/tracks.ts';

export const BAR_DIRECTIONS = ['right', 'left', 'down', 'up'] as const;

/**
 * `ui.progress-bar` v1: a bar filled by an animated value, usually the time of the scene or of the video
 * (docs/index.html#animacao-vinculo). It has no text.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const progressBarEntry = defineEntry({
  id: 'ui.progress-bar',
  version: 1,
  name: 'Barra de progresso',
  description: 'Barra que enche com um valor animado: o tempo da cena ou do vídeo, por um vínculo, ou pontos escritos. Em pé ou deitada, para qualquer lado.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: true, min: 0, max: 1080, label: 'Canto esquerdo x (px)' },
    y: { type: 'integer', required: true, min: 0, max: 1920, label: 'Canto de cima y (px)' },
    width: { type: 'integer', required: true, min: 4, max: 1080, label: 'Largura (px)' },
    height: { type: 'integer', required: true, min: 4, max: 1920, label: 'Altura (px)' },
    progress: { type: 'track', required: true, min: 0, max: 1, label: 'Quanto está cheia', description: '0 é vazia e 1 é cheia. Com { "link": "scene.progress" }, enche até o último quadro da cena.' },
    direction: { type: 'enum', required: false, default: 'right', values: [...BAR_DIRECTIONS], label: 'Enche para', description: 'right é da esquerda para a direita; up é de baixo para cima.' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor da parte cheia' },
    trackColor: { type: 'color', required: false, default: 'muted', label: 'Cor do trilho' },
    trackOpacity: { type: 'number', required: false, default: 0.3, min: 0, max: 1, label: 'Opacidade do trilho', description: '0 deixa só a parte cheia.' },
    radius: { type: 'integer', required: false, default: 960, min: 0, max: 960, label: 'Canto redondo (px)', description: 'Vale até a metade do lado menor: o padrão é a ponta toda redonda, e 0 é reta.' },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL, props: { x: { max: 1920 }, y: { max: 1080 }, width: { max: 1920 }, height: { max: 1080 } } } },
});

export interface ProgressBarProps {
  x: number;
  y: number;
  width: number;
  height: number;
  progress: TrackValue;
  direction: (typeof BAR_DIRECTIONS)[number];
  color: string;
  trackColor: string;
  trackOpacity: number;
  radius: number;
}
