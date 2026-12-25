import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `texture.particles` v1: specks that leave a point and vanish on the way (Shiva Labs: the dust that comes out of
 * the cooler and goes away with the cleaning). Crisp dots, no glow and no blur.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const particlesEntry = defineEntry({
  id: 'texture.particles',
  version: 1,
  name: 'Partículas',
  description: 'Pontos nítidos que saem de um lugar e somem no caminho, com semente. Um quadro ou uma palavra pode limpar todos.',
  category: 'texture',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    count: { type: 'integer', required: false, default: 40, min: 1, max: 60, label: 'Quantidade' },
    seed: { type: 'integer', required: false, default: 1, min: 0, max: 2147483647, label: 'Semente' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Origem x (px)' },
    y: { type: 'integer', required: false, default: 900, min: 0, max: 1920, label: 'Origem y (px)' },
    radius: { type: 'integer', required: false, default: 120, min: 0, max: 600, label: 'Raio de onde saem (px)' },
    reach: { type: 'integer', required: false, default: 320, min: 40, max: 1200, label: 'Distância que percorrem (px)' },
    life: { type: 'integer', required: false, default: 75, min: 20, max: 300, label: 'Quadros de cada uma no ar' },
    size: { type: 'integer', required: false, default: 14, min: 6, max: 40, label: 'Diâmetro da maior (px)' },
    opacity: { type: 'number', required: false, default: 0.35, min: 0.1, max: 1, label: 'Opacidade' },
    color: { type: 'color', required: false, label: 'Cor', description: 'Sem valor, a cor de texto secundário da superfície.' },
    clearAt: { type: 'integer', required: false, min: 0, max: 5390, label: 'Quadro da limpeza', description: 'Depois dele nenhuma sai, e as que estão no ar vão embora em 12 quadros.' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da limpeza (índice)', description: 'Limpa nesta palavra da transcrição, no lugar de clearAt.' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { x: { default: 960, max: 1920 }, y: { default: 540, max: 1080 }, clearAt: { max: 35_990 } },
    },
  },
});

export interface ParticlesProps {
  count: number;
  seed: number;
  x: number;
  y: number;
  radius: number;
  reach: number;
  life: number;
  size: number;
  opacity: number;
  color?: string;
  clearAt?: number;
  cueWord?: number;
}
