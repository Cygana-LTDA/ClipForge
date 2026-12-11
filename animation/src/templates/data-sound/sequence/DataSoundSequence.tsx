import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { MetricView } from '../MetricView.tsx';
import type { DataSoundSequenceProps } from './manifest.ts';
import { metricSlots, slotAt } from './slots.ts';

/**
 * data-sound.sequence v1. Only the active metric is mounted, keyed by its
 * index: crossing a slot boundary remounts it from scratch, which is the
 * hard cut of the format (nothing of the previous metric survives).
 */
export function DataSoundSequence({ props }: { props: DataSoundSequenceProps }) {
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
    />
  );
}
