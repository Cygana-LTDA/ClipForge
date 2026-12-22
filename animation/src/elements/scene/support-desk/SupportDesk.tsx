import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { DRIVE } from '../objects/office.ts';
import { Stage } from '../perspective/Stage.tsx';
import { BESIDE_PERSON, deskCamera, deskSolids, personReach, TABLE, VIEWS } from './logic.ts';
import type { SupportDeskPropsV2 } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

function Desk({ props, version }: { props: SupportDeskPropsV2; version: keyof typeof BESIDE_PERSON }) {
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
  const beside = BESIDE_PERSON[version];
  const views = props.person ? beside.views : VIEWS;
  return (
    <Stage
      camera={deskCamera(views[props.cameraFrom], views[props.cameraTo], frame, durationInFrames)}
      table={TABLE}
      solids={deskSolids(brand, frame, cues, label, accent, props.person !== undefined, beside.notes)}
      people={props.person ? [{ layer: props.person, ...beside.person, reach: personReach(brand, frame, cues) }] : []}
    />
  );
}

const hosts = (props: SupportDeskPropsV2) => (props.person ? [props.person] : []);

/** scene.support-desk v1 and v2: v1 has no `person`. */
export function SupportDesk({ props }: { props: SupportDeskPropsV2 }) {
  return <Desk props={props} version={2} />;
}
SupportDesk.hosts = hosts;

/** scene.support-desk v3. */
export function SupportDeskV3({ props }: { props: SupportDeskPropsV2 }) {
  return <Desk props={props} version={3} />;
}
SupportDeskV3.hosts = hosts;
