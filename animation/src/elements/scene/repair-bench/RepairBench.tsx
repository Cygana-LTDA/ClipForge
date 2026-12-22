import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { TAG } from '../objects/repair.ts';
import { Stage } from '../perspective/Stage.tsx';
import { benchCamera, benchSolids, TABLE, VIEWS } from './logic.ts';
import type { RepairBenchProps } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.repair-bench v1. */
export function RepairBench({ props }: { props: RepairBenchProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const accent = useColor('accent');
  const face = useTitleFace();
  const cues = {
    name: useCue(props.nameAt, props.nameAtWord),
    seat: useCue(props.seatAt, props.seatAtWord),
    screw: useCue(props.screwAt, props.screwAtWord),
    plug: useCue(props.plugAt, props.plugAtWord),
    spin: useCue(props.spinAt, props.spinAtWord),
  };
  const label = { text: props.label, size: fitSize(face, props.label, TAG.text.w, 66) };
  const camera = benchCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames);
  return <Stage camera={camera} table={TABLE} solids={benchSolids(brand, camera, frame, cues, label, accent)} />;
}
