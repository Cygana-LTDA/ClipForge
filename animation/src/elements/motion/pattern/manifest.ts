import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';

/**
 * `motion.pattern` v1: another layer drawn many times by one rule, each copy in its own place and, if asked, in its own time
 * (docs/index.html#animacao-padrao). The whole look is in the rule, and the rule has no default. What may be repeated is in
 * validate/layer-hosting.ts.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const patternEntry = defineEntry({
  id: 'motion.pattern',
  version: 1,
  name: 'Repetir em padrão',
  description: 'Outra camada da cena aparece muitas vezes, com uma regra só: onde cada cópia fica, quando ela se mexe e quanto ela varia, por uma semente. A mesma semente dá sempre o mesmo desenho.',
  category: 'motion',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    content: layerRefField('Camada que se repete'),
    rule: { type: 'pattern', required: true, label: 'Regra', description: 'Quantas cópias, onde, quando e com quanta variação.' },
    anchorX: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponto do desenho, x (px)', description: 'O ponto da camada que vai para o lugar de cada cópia, onde ela se desenha sozinha: o meio do ícone, por exemplo. É em volta dele que a cópia gira e cresce.' },
    anchorY: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponto do desenho, y (px)' },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL, props: { anchorY: { max: 1080 } } } },
});

export interface PatternProps {
  content: string;
  /** Read by time/pattern.ts. */
  rule: object;
  anchorX: number;
  anchorY: number;
}
