import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { DRIVE } from '../objects/office.ts';
import { Stage } from '../perspective/Stage.tsx';
import { deskCamera, deskSolids, PERSON, personReach, TABLE, VIEWS, VIEWS_WITH_PERSON } from './logic.ts';
import type { SupportDeskPropsV2 } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.support-desk v1 and v2: v1 has no `person`. */
export function SupportDesk({ props }: { props: SupportDeskPropsV2 }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const accent = useColor('accent');
  const face = useTitleFace();
  const cues = {
    plug: useCue(props.plugAt, props.plugAtWord),
    files: useCue(props.filesAt, props.filesAtWord),
    test: useCue(props.testAt, props.testAtWord),
    done: useCue(props.doneAt, props.doneAtWord),
  };
  const label = { text: props.label, size: fitSize(face, props.label, DRIVE.label.w - 28, 72) };
  const views = props.person ? VIEWS_WITH_PERSON : VIEWS;
  return (
    <Stage
      camera={deskCamera(views[props.cameraFrom], views[props.cameraTo], frame, durationInFrames)}
      table={TABLE}
      solids={deskSolids(brand, frame, cues, label, accent, props.person !== undefined)}
      people={props.person ? [{ layer: props.person, ...PERSON, reach: personReach(brand, frame, cues) }] : []}
    />
  );
}

SupportDesk.hosts = (props: SupportDeskPropsV2) => (props.person ? [props.person] : []);
