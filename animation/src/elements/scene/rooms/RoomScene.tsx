import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { TALLEST } from '../../character/team/paint.ts';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { stagedAt } from '../perspective/walk.ts';
import type { RoomProps } from './entry.ts';
import { reachOf, shotAt, walkerOf, type Room } from './visit.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** One room of the family as a component of the catalog. */
export function roomScene({ visit, light, shadow, label: name, at }: Room) {
  function RoomScene({ props }: { props: RoomProps }) {
    const { frame, durationInFrames } = useFrameInfo();
    const brand = useBrand();
    const { ground } = useSurface();
    const accent = useColor('accent');
    const face = useTitleFace();
    const starts = useCues(props.shots.length, props.shots.map(({ atWord }) => atWord), 0);
    const cues = {
      shots: props.shots.map(({ shot }, i) => ({ shot, at: starts[i] })),
      arrive: useCue(props.arriveAt, props.arriveAtWord),
      show: useCue(props.showAt, props.showAtWord),
      start: useCue(props.startAt, props.startAtWord),
      end: useCue(props.endAt, props.endAtWord),
    };
    const label = { text: props.label, done: props.doneLabel, size: Math.min(...[props.label, props.doneLabel].map((text) => fitSize(face, text, name.w, name.size))) };
    const { shot, camera, person } = shotAt(visit, cues, frame, durationInFrames);
    const { places, bodies } = at(brand, camera, { shot, frame, cues, label, ground, accent });
    const { x, y, ...staged } = stagedAt(walkerOf(visit, cues, frame), camera, frame, TALLEST);
    const { height, size, wide } = visit;
    return (
      <RoomStage
        camera={camera}
        places={places}
        bodies={bodies}
        light={light}
        background={ground}
        people={person ? [{ layer: props.person, x, y, z: size.floor, height, staged, reach: reachOf(visit, cues, frame), light, shadow, ...(wide && frame >= cues.arrive ? { wide } : {}) }] : []}
      />
    );
  }
  RoomScene.hosts = (props: RoomProps) => [props.person];
  return RoomScene;
}
