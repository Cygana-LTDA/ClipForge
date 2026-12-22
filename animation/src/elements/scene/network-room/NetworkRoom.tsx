import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { TAG } from '../objects/network.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { beside, layoutOf, LIGHT, PERSON, PERSON_LIGHT, personReach, roomBodies, roomPlaces, VIEWS } from './logic.ts';
import type { NetworkRoomProps } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.network-room v1. */
export function NetworkRoom({ props }: { props: NetworkRoomProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const { ground, shadow } = useSurface();
  const accent = useColor('accent');
  const face = useTitleFace();
  const cues = {
    plug: useCue(props.plugAt, props.plugAtWord),
    link: useCue(props.linkAt, props.linkAtWord),
    signal: useCue(props.signalAt, props.signalAtWord),
    done: useCue(props.doneAt, props.doneAtWord),
    tag: useCue(props.tagAt, props.tagAtWord),
  };
  const label = { text: props.label, size: fitSize(face, props.label, TAG.w - TAG.point - 44, 54) };
  const bodies = roomBodies(brand, { layout: layoutOf(props.person !== undefined), frame, cues, label, accent, tip: brand.colors.accentHi });
  const view = (name: NetworkRoomProps['cameraFrom']) => (props.person ? beside(VIEWS[name]) : VIEWS[name]);
  return (
    <RoomStage
      camera={slowCamera(view(props.cameraFrom), view(props.cameraTo), frame, durationInFrames)}
      places={roomPlaces(ground, shadow)}
      bodies={bodies}
      light={LIGHT}
      background={ground}
      people={props.person ? [{ layer: props.person, ...PERSON, reach: personReach(frame, cues), light: PERSON_LIGHT, shadow: roomPlaces(ground, shadow)[1].shadow }] : []}
    />
  );
}

NetworkRoom.hosts = (props: NetworkRoomProps) => (props.person ? [props.person] : []);
