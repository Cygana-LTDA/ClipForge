import { BOTH_SIZES, defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { HORIZONTAL_SHARED, HORIZONTAL_TITLE, MAX_FRAMES_PER_METRIC, METRIC_FIELDS, METRIC_FIELDS_V3, METRIC_FIELDS_V4, MIN_FRAMES_PER_METRIC, SHARED_FIELDS, SHARED_FIELDS_V2, SHARED_FIELDS_V3, type MetricProps, type SharedProps } from '../props.ts';

/**
 * `data-sound.sequence` v1: the whole DataSound structure in one scene
 * (docs/index.html#animacao-catalogo: 24–25 s, 5–7 metrics of ~3.3–4 s, no intro),
 * with `durationRule: perItem` over `metrics`. The scene is split evenly
 * among the metrics; each metric is drawn exactly like `data-sound.metric`
 * and the pagination dots are automatic.
 */
export const dataSoundSequenceEntry = defineEntry({
  id: 'data-sound.sequence',
  version: 1,
  name: 'DataSound — sequência',
  description: 'Vídeo DataSound inteiro numa cena: N métricas com corte seco entre elas, paginação automática; duração por métrica.',
  category: 'data-sound',
  owner: 'livre',
  durationRule: { kind: 'perItem', itemsProp: 'metrics', minFramesPerItem: MIN_FRAMES_PER_METRIC, maxFramesPerItem: MAX_FRAMES_PER_METRIC },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    metrics: {
      type: 'list',
      required: true,
      min: 1,
      max: 12,
      of: { type: 'object', fields: METRIC_FIELDS },
      label: 'Métricas',
      description: 'Na ordem de exibição; o formato pede de 5 a 7.',
    },
    ...SHARED_FIELDS,
  },
});

/** `data-sound.sequence` v2 (15/12/2026): same as v1 with `layout` defaulting to `safe` (see dataSoundMetricEntryV2). */
export const dataSoundSequenceEntryV2 = defineEntry({
  ...dataSoundSequenceEntry,
  version: 2,
  description: 'Vídeo DataSound inteiro numa cena: N métricas com corte seco entre elas, paginação automática; duração por métrica; layout seguro por padrão.',
  props: { ...dataSoundSequenceEntry.props, ...SHARED_FIELDS_V2 },
});

/** `data-sound.sequence` v3: v2 with `surface`, the ground of the brand; on `dark` it draws the same pixels. */
export const dataSoundSequenceEntryV3 = defineEntry({
  ...dataSoundSequenceEntryV2,
  version: 3,
  constraints: { ...dataSoundSequenceEntryV2.constraints, sizes: BOTH_SIZES },
  props: { ...dataSoundSequenceEntryV2.props, metrics: { ...dataSoundSequenceEntryV2.props.metrics, of: { type: 'object', fields: METRIC_FIELDS_V3 } }, ...SHARED_FIELDS_V3 },
  formats: { horizontal: { props: { metrics: { of: { fields: { title: HORIZONTAL_TITLE } } }, ...HORIZONTAL_SHARED } } },
});

/** `data-sound.sequence` v4: v3 with the metrics of `data-sound.metric` v4. */
export const dataSoundSequenceEntryV4 = defineEntry({
  ...dataSoundSequenceEntryV3,
  version: 4,
  props: { ...dataSoundSequenceEntryV3.props, metrics: { ...dataSoundSequenceEntryV3.props.metrics, of: { type: 'object', fields: METRIC_FIELDS_V4 } } },
});

export interface DataSoundSequenceProps extends SharedProps {
  metrics: MetricProps[];
}
