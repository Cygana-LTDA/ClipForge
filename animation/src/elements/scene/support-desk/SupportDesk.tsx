import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { WIDE_LABEL } from '../objects/office.ts';
import { Stage } from '../perspective/Stage.tsx';
import { BESIDE_PERSON, deskCamera, deskSolids, personReach, VIEWS, VIEWS_AD } from './logic.ts';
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
  const beside = BESIDE_PERSON[version];
  const wide = beside.panel === WIDE_LABEL;
  const label = { text: props.label, size: fitSize(face, props.label, beside.panel.w - (wide ? 20 : 28), wide ? 84 : 72) };
  const views = props.person ? beside.views : version === 'ad' ? VIEWS_AD : VIEWS;
  return (
    <Stage
      camera={deskCamera(views[props.cameraFrom], views[props.cameraTo], frame, durationInFrames)}
      table={beside.table}
      solids={deskSolids(brand, frame, cues, label, accent, props.person !== undefined, beside.notes, beside.panel)}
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

/** scene.support-desk v4: the label across the drive and, in an ad, the camera that keeps drive and notebook in the free area. */
export function SupportDeskV4({ props }: { props: SupportDeskPropsV2 }) {
  return <Desk props={props} version={props.area === 'ad' ? 'ad' : 4} />;
}
SupportDeskV4.hosts = hosts;

/** scene.support-desk v3. */
export function SupportDeskV3({ props }: { props: SupportDeskPropsV2 }) {
  return <Desk props={props} version={3} />;
}
SupportDeskV3.hosts = hosts;
