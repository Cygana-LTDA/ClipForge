import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { FOLDER } from '../objects/meeting.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { LIGHT, meetingBodies, meetingFloor, VIEWS } from './logic.ts';
import type { MeetingTableProps } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.meeting-table v1. */
export function MeetingTable({ props }: { props: MeetingTableProps }) {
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
  const camera = slowCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames);
  return <RoomStage camera={camera} places={meetingFloor(ground)} bodies={meetingBodies(brand, camera, { frame, cues, label, accent })} light={LIGHT} background={ground} />;
}
