import { SurfaceProvider } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { MetricView } from '../MetricView.tsx';
import type { DataSoundSequenceProps } from './manifest.ts';
import { metricSlots, slotAt } from './slots.ts';

// Calls a hook, so it is named like one; returns the frame of the given version.
function useMetricFrame(props: DataSoundSequenceProps, repaintIcon: boolean, settled = false) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  const slots = metricSlots(props.metrics.length, durationInFrames);
  const slot = slotAt(slots, frame);
  return (
    <MetricView
      key={slot.index}
      metric={props.metrics[slot.index]}
      shared={props}
      page={{ index: slot.index, count: props.metrics.length }}
      frame={frame - slot.from}
      durationInFrames={slot.durationInFrames}
      absoluteFrame={absoluteFrame}
      propBase={`/metrics/${slot.index}`}
      repaintIcon={repaintIcon}
      settled={settled}
    />
  );
}

/**
 * data-sound.sequence v1. Only the active metric is mounted, keyed by its
 * index: crossing a slot boundary remounts it from scratch, which is the
 * hard cut of the format (nothing of the previous metric survives).
 */
export function DataSoundSequence({ props }: { props: DataSoundSequenceProps }) {
  return useMetricFrame(props, false);
}

/** data-sound.sequence v2 (15/12/2026): default layout `safe` and the ghost icon re-rastered every frame (see DataSoundMetricV2). */
export function DataSoundSequenceV2({ props }: { props: DataSoundSequenceProps }) {
  return useMetricFrame(props, true);
}

function SequenceOnSurface({ props, settled }: { props: DataSoundSequenceProps; settled?: boolean }) {
  return useMetricFrame(props, true, settled);
}

/** data-sound.sequence v3: v2 on a surface of the brand. A template has no ground layer, so the scene declares it itself. */
export function DataSoundSequenceV3({ props, settled }: { props: DataSoundSequenceProps; settled?: boolean }) {
  return (
    <SurfaceProvider name={props.surface ?? 'dark'}>
      <SequenceOnSurface props={props} settled={settled} />
    </SurfaceProvider>
  );
}

/** data-sound.sequence v4: v3 with the lines of the title balanced and every text of `safe` inside the conservative margins. */
export function DataSoundSequenceV4({ props }: { props: DataSoundSequenceProps }) {
  return <DataSoundSequenceV3 props={props} settled />;
}
