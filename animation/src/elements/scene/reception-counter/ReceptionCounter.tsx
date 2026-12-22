import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize, textWidth } from '../../text/shared/glyphs.ts';
import { BALLOON, SIGN } from '../objects/reception.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { beside, layoutOf, LIGHT, PERSON, PERSON_LIGHT, personReach, receptionBodies, receptionPlaces, signTurn, VIEWS, type Label } from './logic.ts';
import type { ReceptionCounterProps } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** Frame of each conversation: its word, its frame, or one after the other. */
function useChannelCues(channels: ReceptionCounterProps['channels']): number[] {
  const spoken = channels.flatMap(({ atWord }) => (atWord === undefined ? [] : [atWord]));
  const heard = useCues(spoken.length, spoken, 0);
  let next = 0;
  return channels.map(({ at, atWord }, i) => (atWord === undefined ? (at ?? 20 + i * 24) : heard[next++]));
}

/** scene.reception-counter v1. */
export function ReceptionCounter({ props }: { props: ReceptionCounterProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const brand = useBrand();
  const { ground } = useSurface();
  const accent = useColor('accent');
  const face = useTitleFace();
  const layout = layoutOf(props.person !== undefined);
  const cues = {
    channels: useChannelCues(props.channels),
    gather: useCue(props.gatherAt, props.gatherAtWord),
    ticket: useCue(props.ticketAt, props.ticketAtWord),
    open: useCue(props.openAt, props.openAtWord),
    reply: useCue(props.replyAt, props.replyAtWord),
  };
  const label = (text: string, room: number, max: number, prop: string): Label => {
    const size = fitSize(face, text, room, max);
    return { text, size, width: textWidth(face, text, size), prop };
  };
  const inBalloon = (text: string, prop: string) => label(text, layout.widest - 2 * BALLOON.pad, 64, prop);
  const bodies = receptionBodies(brand, {
    frame,
    cues,
    layout,
    labels: {
      channels: props.channels.map(({ text }, i) => inBalloon(text, `/channels/${i}/text`)),
      signs: [label(props.signBefore, SIGN.w - 76, 58, '/signBefore'), label(props.signAfter, SIGN.w - 76, 58, '/signAfter')],
      hello: inBalloon(props.hello, '/hello'),
      answer: inBalloon(props.answer, '/answer'),
    },
    colors: { accent, light: brand.colors.accentLight, gray: brand.colors.lightGray },
  });
  const places = receptionPlaces(ground, layout, signTurn(frame, cues.open));
  const view = (name: ReceptionCounterProps['cameraFrom']) => (props.person ? beside(VIEWS[name]) : VIEWS[name]);
  return (
    <RoomStage
      camera={slowCamera(view(props.cameraFrom), view(props.cameraTo), frame, durationInFrames)}
      places={places}
      bodies={bodies}
      light={LIGHT}
      background={ground}
      people={props.person ? [{ layer: props.person, ...PERSON, reach: personReach(frame, cues, layout), light: PERSON_LIGHT, shadow: places[1].shadow }] : []}
    />
  );
}

ReceptionCounter.hosts = (props: ReceptionCounterProps) => (props.person ? [props.person] : []);
