import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { MAX_FRAMES_PER_METRIC, METRIC_FIELDS, MIN_FRAMES_PER_METRIC, SHARED_FIELDS, type MetricProps, type SharedProps } from '../props.ts';

/**
 * `data-sound.metric` v1: ONE DataSound metric per scene (docs/motor-animacao.md
 * 8.4). Use one scene per metric when scenes follow the narration (timing by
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
  durationRule: { kind: 'range', minFrames: MIN_FRAMES_PER_METRIC, maxFrames: MAX_FRAMES_PER_METRIC },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    ...METRIC_FIELDS,
    page: { type: 'integer', required: false, min: 1, max: 12, label: 'Página (1 = primeira)' },
    pageCount: { type: 'integer', required: false, min: 1, max: 12, label: 'Total de métricas' },
    ...SHARED_FIELDS,
  },
});

export interface DataSoundMetricProps extends MetricProps, SharedProps {
  page?: number;
  pageCount?: number;
}
