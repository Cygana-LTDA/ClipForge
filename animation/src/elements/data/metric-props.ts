/** Props every metric element repeats (no JSX: imported by the manifests). */
import { DECIMALS_VALUES, LOCALE_VALUES, NOTATION_VALUES, type DecimalsProp, type NumberLocale, type Notation } from './shared-props.ts';

export const POINT_FIELD = { type: 'integer', required: false, min: 0, max: 4999, label: 'Ponto da série', description: 'Posição do ponto, a partir de 0. Sem valor, o último.' } as const;

export const METRIC_FORMAT_FIELDS = {
  notation: { type: 'enum' as const, required: false, default: 'plain', values: [...NOTATION_VALUES], label: 'Notação' },
  decimals: { type: 'enum' as const, required: false, default: 'auto', values: [...DECIMALS_VALUES], label: 'Casas decimais', description: '`auto` usa as casas do próprio dado.' },
  lang: { type: 'enum' as const, required: false, default: 'pt-BR', values: [...LOCALE_VALUES], label: 'Idioma do número' },
};

export interface MetricFormatProps {
  notation: Notation;
  decimals: DecimalsProp;
  lang: NumberLocale;
}
