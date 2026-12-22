import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { DRIVE } from '../objects/office.ts';
import { Stage } from '../perspective/Stage.tsx';
import { deskCamera, deskSolids, TABLE, VIEWS } from './logic.ts';
import type { SupportDeskProps } from './manifest.ts';

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.support-desk v1. */
export function SupportDesk({ props }: { props: SupportDeskProps }) {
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
  return <Stage camera={deskCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames)} table={TABLE} solids={deskSolids(brand, frame, cues, label, accent)} />;
}
