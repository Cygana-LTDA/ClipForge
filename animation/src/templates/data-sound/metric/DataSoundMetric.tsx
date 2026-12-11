import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { MetricView } from '../MetricView.tsx';
import type { DataSoundMetricProps } from './manifest.ts';

/**
 * data-sound.metric v1. Pagination shows only with both page and pageCount;
 * a page beyond pageCount highlights no dot (the validator cannot compare
 * two props, and the template never rewrites document values).
 */
export function DataSoundMetric({ props }: { props: DataSoundMetricProps }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  const page = props.page !== undefined && props.pageCount !== undefined ? { index: props.page - 1, count: props.pageCount } : null;
  return <MetricView metric={props} shared={props} page={page} frame={frame} durationInFrames={durationInFrames} absoluteFrame={absoluteFrame} propBase="" />;
}
