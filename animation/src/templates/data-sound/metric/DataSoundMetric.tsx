import { SurfaceProvider } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { MetricView } from '../MetricView.tsx';
import type { DataSoundMetricProps } from './manifest.ts';

// Calls a hook, so it is named like one; returns the frame of the given version.
function useMetricFrame(props: DataSoundMetricProps, repaintIcon: boolean) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  const page = props.page !== undefined && props.pageCount !== undefined ? { index: props.page - 1, count: props.pageCount } : null;
  return (
    <MetricView metric={props} shared={props} page={page} frame={frame} durationInFrames={durationInFrames} absoluteFrame={absoluteFrame} propBase="" repaintIcon={repaintIcon} />
  );
}

/**
 * data-sound.metric v1. Pagination shows only with both page and pageCount;
 * a page beyond pageCount highlights no dot (the validator cannot compare
 * two props, and the template never rewrites document values).
 */
export function DataSoundMetric({ props }: { props: DataSoundMetricProps }) {
  return useMetricFrame(props, false);
}

/**
 * data-sound.metric v2 (15/12/2026): default layout `safe` (resolved before
 * the component sees the props) and the ghost icon re-rastered on every frame
 * (MetricViewProps.repaintIcon). v1 keeps its exact frames.
 */
export function DataSoundMetricV2({ props }: { props: DataSoundMetricProps }) {
  return useMetricFrame(props, true);
}

function MetricOnSurface({ props }: { props: DataSoundMetricProps }) {
  return useMetricFrame(props, true);
}

/** data-sound.metric v3: v2 on a surface of the brand. A template has no ground layer, so the scene declares it itself. */
export function DataSoundMetricV3({ props }: { props: DataSoundMetricProps }) {
  return (
    <SurfaceProvider name={props.surface ?? 'dark'}>
      <MetricOnSurface props={props} />
    </SurfaceProvider>
  );
}
