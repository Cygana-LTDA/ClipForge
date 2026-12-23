import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { NOTE } from '../objects/studio.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { beside, type Layout, LAYOUTS, ON_FLOOR, PERSON, personReach, studioBodies, studioFloor, unlitFloor, VIEWS } from './logic.ts';
import type { LightStudioPropsV2 } from './manifest.ts';

/** The floor in the light: the clear surface of the brand, a step darker than the ready page. */
const LIT_FLOOR = { lit: '#E9E9E9', seam: '#CECECE' } as const;

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

function Studio({ props, together }: { props: LightStudioPropsV2; together: Layout }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const { ground } = useSurface();
  const accent = useColor('accent');
  const face = useTitleFace();
  const cues = {
    draw: useCue(props.drawAt, props.drawAtWord),
    ready: useCue(props.readyAt, props.readyAtWord),
    phone: useCue(props.phoneAt, props.phoneAtWord),
    click: useCue(props.clickAt, props.clickAtWord),
    note: useCue(props.noteAt, props.noteAtWord),
  };
  const label = { text: props.label, size: fitSize(face, props.label, NOTE.text, 56) };
  const layout = props.person ? together : LAYOUTS.alone;
  const bodies = studioBodies(brand, frame, cues, label, { accent, note: brand.colors.accentHi }, layout);
  const camera = slowCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames);
  return (
    <RoomStage
      camera={props.person ? beside(camera) : camera}
      places={studioFloor(brand, frame, cues, bodies, { ground, ...LIT_FLOOR }, layout)}
      bodies={bodies}
      light={ON_FLOOR}
      background={ground}
      people={props.person && layout.pad ? [{ layer: props.person, ...PERSON, reach: personReach(frame, cues, layout.pad), light: ON_FLOOR, shadow: unlitFloor(ground) }] : []}
    />
  );
}

const hosts = (props: LightStudioPropsV2) => (props.person ? [props.person] : []);

/** scene.light-studio v1 and v2: v1 has no `person`. */
export function LightStudio({ props }: { props: LightStudioPropsV2 }) {
  return <Studio props={props} together={LAYOUTS.person} />;
}
LightStudio.hosts = hosts;

/** scene.light-studio v3: the pad of notes nearer to the character. */
export function LightStudioV3({ props }: { props: LightStudioPropsV2 }) {
  return <Studio props={props} together={LAYOUTS.personV3} />;
}
LightStudioV3.hosts = hosts;
