import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { FOLDER } from '../objects/meeting.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { beside, LAYOUTS, LIGHT, meetingBodies, meetingFloor, PERSON, personReach, VIEWS } from './logic.ts';
import type { MeetingTablePropsV2 } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.meeting-table v1 and v2: v1 has no `person`. */
export function MeetingTable({ props }: { props: MeetingTablePropsV2 }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const { ground } = useSurface();
  // The red of the material, not the accent of the surface, which on black is pink.
  const accent = useColor('accent');
  const face = useTitleFace();
  const cues = {
    open: useCues(4, props.openAtWords, props.openEvery, props.openAt),
    gather: useCue(props.gatherAt, props.gatherAtWord),
    case: useCue(props.caseAt, props.caseAtWord),
    owner: useCue(props.ownerAt, props.ownerAtWord),
    start: useCue(props.startAt, props.startAtWord),
    end: useCue(props.endAt, props.endAtWord),
  };
  // One size for both names: the letters do not jump when it changes.
  const label = { text: props.label, done: props.doneLabel, size: Math.min(...[props.label, props.doneLabel].map((text) => fitSize(face, text, FOLDER.label.w, 54))) };
  const seen = slowCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames);
  const camera = props.person ? beside(seen) : seen;
  const places = meetingFloor(ground);
  return (
    <RoomStage
      camera={camera}
      places={places}
      bodies={meetingBodies(brand, camera, { frame, cues, label, accent, layout: props.person ? LAYOUTS.person : LAYOUTS.alone })}
      light={LIGHT}
      background={ground}
      people={props.person ? [{ layer: props.person, ...PERSON, reach: personReach(frame, cues), light: LIGHT, shadow: places[0].shadow }] : []}
    />
  );
}

MeetingTable.hosts = (props: MeetingTablePropsV2) => (props.person ? [props.person] : []);
