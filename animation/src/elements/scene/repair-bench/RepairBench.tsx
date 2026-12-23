import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { TAG } from '../objects/repair.ts';
import { Stage } from '../perspective/Stage.tsx';
import { benchCamera, benchSolids, PERSON, personReach, TABLE, TABLE_AD, VIEWS, VIEWS_AD, VIEWS_WITH_PERSON } from './logic.ts';
import type { RepairBenchPropsV2 } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.repair-bench, every version: v1 has no `person`, and only v3 has `area`. */
export function RepairBench({ props }: { props: RepairBenchPropsV2 }) {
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
  const ad = props.area === 'ad';
  const views = ad ? VIEWS_AD : props.person ? VIEWS_WITH_PERSON : VIEWS;
  const camera = benchCamera(views[props.cameraFrom], views[props.cameraTo], frame, durationInFrames);
  return (
    <Stage
      camera={camera}
      table={ad ? TABLE_AD : TABLE}
      solids={benchSolids(brand, camera, frame, cues, label, accent, props.person !== undefined)}
      people={props.person ? [{ layer: props.person, ...PERSON, reach: personReach(frame, cues) }] : []}
    />
  );
}

RepairBench.hosts = (props: RepairBenchPropsV2) => (props.person ? [props.person] : []);
