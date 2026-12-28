import { BOTH_SIZES, defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { HORIZONTAL_SHARED, HORIZONTAL_TITLE, MAX_FRAMES_PER_METRIC, METRIC_FIELDS, METRIC_FIELDS_V3, METRIC_FIELDS_V4, MIN_FRAMES_PER_METRIC, SHARED_FIELDS, SHARED_FIELDS_V2, SHARED_FIELDS_V3, type MetricProps, type SharedProps } from '../props.ts';

/**
 * `data-sound.metric` v1: ONE DataSound metric per scene (docs/index.html#animacao-catalogo,
 * DataSound). Use one scene per metric when scenes follow the narration (timing by
 * word indexes); the cut between scenes is the hard cut of the format.
 * Pagination comes from `page`/`pageCount` (the template cannot see the
 * other scenes). For a fixed-length video in a single scene, use
 * `data-sound.sequence` (perItem); both draw a metric identically.
 */
export const dataSoundMetricEntry = defineEntry({
  id: 'data-sound.metric',
  version: 1,
  name: 'DataSound — métrica',
  description: 'Uma métrica do DataSound: linha desenhada no tempo, eixo Y que reescala, contadores de ano e valor, ícone fantasma e fonte.',
  category: 'data-sound',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: MIN_FRAMES_PER_METRIC, maxFrames: MAX_FRAMES_PER_METRIC },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    ...METRIC_FIELDS,
    page: { type: 'integer', required: false, min: 1, max: 12, label: 'Página (1 = primeira)' },
    pageCount: { type: 'integer', required: false, min: 1, max: 12, label: 'Total de métricas' },
    ...SHARED_FIELDS,
  },
});

/**
 * `data-sound.metric` v2 (15/12/2026): identical props, duration rule and
 * drawing; the default `layout` is `safe` (SHARED_FIELDS_V2) and the ghost
 * icon is re-rastered on every frame (MetricViewProps.repaintIcon, a
 * determinism fix with no visible change). v1 keeps `reference` as default
 * and its exact frames.
 */
export const dataSoundMetricEntryV2 = defineEntry({
  ...dataSoundMetricEntry,
  version: 2,
  description: 'Uma métrica do DataSound: linha desenhada no tempo, eixo Y que reescala, contadores de ano e valor, ícone fantasma e fonte; layout seguro por padrão.',
  props: { ...dataSoundMetricEntry.props, ...SHARED_FIELDS_V2 },
});

/** `data-sound.metric` v3: v2 with `surface`, the ground of the brand; on `dark` it draws the same pixels. */
export const dataSoundMetricEntryV3 = defineEntry({
  ...dataSoundMetricEntryV2,
  version: 3,
  constraints: { ...dataSoundMetricEntryV2.constraints, sizes: BOTH_SIZES },
  props: { ...dataSoundMetricEntryV2.props, ...METRIC_FIELDS_V3, ...SHARED_FIELDS_V3 },
  formats: { horizontal: { props: { title: HORIZONTAL_TITLE, ...HORIZONTAL_SHARED } } },
});

/** `data-sound.metric` v4: v3 with the lines of the title balanced, every text of `safe` inside the conservative margins, and `baby-neutral`. */
export const dataSoundMetricEntryV4 = defineEntry({
  ...dataSoundMetricEntryV3,
  version: 4,
  props: { ...dataSoundMetricEntryV3.props, ...METRIC_FIELDS_V4 },
});

export interface DataSoundMetricProps extends MetricProps, SharedProps {
  page?: number;
  pageCount?: number;
}
