import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import type { TrackValue } from '../../shared/tracks.ts';
import { PROGRESS_LIMIT, walkFields, WIDE_WALK, type WalkProps } from '../../shared/walk-fields.ts';

/**
 * `motion.path` v1: other layers walk along a line drawn by nodes, at the pace the document gives, and the line may be
 * seen (docs/index.html#animacao-caminho). One path, up to eight layers. Every look is an option: with the defaults the
 * layers only change place. A ground cannot walk (validate/layer-hosting.ts).
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const pathEntry = defineEntry({
  id: 'motion.path',
  version: 1,
  name: 'Andar por um caminho',
  description: 'Até oito camadas da cena andam por uma linha desenhada por nós, sozinhas ou em fila, com a linha à vista ou não. O que elas já fazem sozinhas continua acontecendo.',
  category: 'motion',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    path: { type: 'path', required: true, label: 'Caminho', description: 'Nós em pixels da tela. Sem puxador, a curva sai dos nós vizinhos.' },
    progress: { type: 'track', required: true, along: 'path', min: -PROGRESS_LIMIT, max: PROGRESS_LIMIT, label: 'Andamento', description: '0 é o começo do caminho e 1 é o fim, pelo comprimento. Um ponto pode dizer node, o id de um nó, no lugar de value.' },
    ...walkFields(1),
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL, props: WIDE_WALK } },
});

export interface PathProps extends WalkProps {
  path: object;
  progress: TrackValue;
}
