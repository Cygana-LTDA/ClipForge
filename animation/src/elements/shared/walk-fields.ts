/** Props of what walks along a line (walk.ts), shared by `motion.path` and `map.route`. No JSX: imported by manifests. */
import type { PropChange, PropSchema } from '../../manifest/types.ts';
import { LINE_STYLES } from '../diagram/draw.ts';
import { layerRefField } from './layer-ref.ts';
import { DIRECTIONS, SPACINGS, WALK_LINES, type Queue, type WalkLine } from './walk.ts';
import type { LineStyle } from '../diagram/draw.ts';

export const MAX_WALKERS = 8;
/** The progress may pass the ends, and `repeat` with `add` counts laps. */
export const PROGRESS_LIMIT = 100;

/** `least`: 1 when the element is only for moving layers. */
export const walkFields = (least: 0 | 1) => ({
  layers: {
    type: 'list', required: least === 1, ...(least === 0 && { default: [] }), min: least, max: MAX_WALKERS, label: 'Camadas que andam', description: 'A primeira vai na frente.',
    of: {
      type: 'object',
      fields: {
        content: layerRefField('Camada'),
        anchorX: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponto que toca a linha, x (px)', description: 'Na tela, onde a camada se desenha sozinha: o meio do ícone, ou a base de um alfinete.' },
        anchorY: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponto que toca a linha, y (px)' },
        facing: { type: 'number', required: false, default: 0, min: -180, max: 180, label: 'Para onde o desenho aponta (graus)', description: '0 é para a direita, 90 para baixo, 180 para a esquerda e -90 para cima. Só conta com direction.' },
      },
    },
  },
  spacing: { type: 'number', required: false, default: 0, min: 0, max: 4000, label: 'Distância na fila', description: 'De uma camada à próxima. 0 deixa todas no mesmo ponto.' },
  spacingIn: { type: 'enum', required: false, default: 'px', values: [...SPACINGS], label: 'Distância contada em', description: 'px: sempre o mesmo espaço. frames: cada uma repete a da frente quadros depois, e a fila junta onde o movimento é lento e abre onde é rápido.' },
  direction: { type: 'enum', required: false, default: 'none', values: [...DIRECTIONS], label: 'Direção do desenho', description: 'none não gira; rotate aponta para onde anda; flip só espelha para a esquerda ou para a direita.' },
  turnReach: { type: 'number', required: false, default: 30, min: 1, max: 400, label: 'Suavidade da virada (px)', description: 'Trecho da linha, antes e depois do ponto, de onde sai a direção. Maior vira mais devagar.' },
  line: { type: 'enum', required: false, default: 'none', values: [...WALK_LINES], label: 'Linha', description: 'none não desenha; follow termina na primeira camada, na ida e na volta; stay deixa desenhado o que já foi percorrido; whole mostra o caminho inteiro.' },
  lineColor: { type: 'color', required: false, default: 'fg', label: 'Cor da linha' },
  lineWidth: { type: 'integer', required: false, default: 8, min: 3, max: 60, label: 'Espessura da linha (px)' },
  lineStyle: { type: 'enum', required: false, default: 'solid', values: [...LINE_STYLES], label: 'Traço da linha' },
}) satisfies Record<string, PropSchema>;

/** `formats.horizontal.props` of `walkFields`. */
export const WIDE_WALK: Record<string, PropChange> = { layers: { of: { fields: { anchorY: { max: 1080 } } } } };

export interface WalkProps extends Queue {
  line: WalkLine;
  lineColor: string;
  lineWidth: number;
  lineStyle: LineStyle;
}
