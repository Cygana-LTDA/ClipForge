import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';

export const WIPE_SHAPES = ['circle', 'band'] as const;

/**
 * `motion.clip-wipe` v1: reveals another layer with a crisp moving edge, a circle that opens from a
 * focus (Cygana) or a front at 45° that crosses the frame (AtomX). What is under it stays as it is.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const clipWipeEntry = defineEntry({
  id: 'motion.clip-wipe',
  version: 1,
  name: 'Revelação por recorte',
  description: 'Revela outra camada da cena com borda nítida: círculo que abre de um ponto ou frente a 45° que atravessa o quadro. Serve ao antes e depois.',
  category: 'motion',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 6, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    content: layerRefField('Camada revelada'),
    shape: { type: 'enum', required: false, default: 'circle', values: [...WIPE_SHAPES], label: 'Forma' },
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 5394, label: 'Quadro em que começa' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'Começa nesta palavra da transcrição, no lugar de startAt.' },
    frames: { type: 'integer', required: false, default: 16, min: 4, max: 60, label: 'Quadros até revelar tudo' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Foco x (px)', description: 'Só no círculo.' },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920, label: 'Foco y (px)', description: 'Só no círculo.' },
    edgeWidth: { type: 'integer', required: false, default: 5, min: 0, max: 16, label: 'Contorno (px)', description: '0 tira o contorno; 1 e 2 são desenhados com 3 px, o mínimo do lint.' },
    edgeColor: { type: 'color', required: false, label: 'Cor do contorno', description: 'Sem valor, a cor de linha da marca.' },
  },
});

export interface ClipWipeProps {
  content: string;
  shape: (typeof WIPE_SHAPES)[number];
  startAt: number;
  cueWord?: number;
  frames: number;
  x: number;
  y: number;
  edgeWidth: number;
  edgeColor?: string;
}
