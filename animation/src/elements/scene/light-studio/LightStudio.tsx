import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize } from '../../text/shared/glyphs.ts';
import { NOTE } from '../objects/studio.ts';
import { RoomStage } from '../perspective/RoomStage.tsx';
import { deskCamera as slowCamera } from '../support-desk/logic.ts';
import { ON_FLOOR, studioBodies, studioFloor, VIEWS } from './logic.ts';
import type { LightStudioProps } from './manifest.ts';

/** The floor in the light: the clear surface of the brand, a step darker than the ready page. */
const LIT_FLOOR = { lit: '#E9E9E9', seam: '#CECECE' } as const;

function useCue(at: number, word: number | undefined): number {
  return useCues(1, word === undefined ? undefined : [word], 0, at)[0];
}

/** scene.light-studio v1. */
export function LightStudio({ props }: { props: LightStudioProps }) {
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
  const bodies = studioBodies(brand, frame, cues, label, { accent, note: brand.colors.accentHi });
  return (
    <RoomStage
      camera={slowCamera(VIEWS[props.cameraFrom], VIEWS[props.cameraTo], frame, durationInFrames)}
      places={studioFloor(brand, frame, cues, bodies, { ground, ...LIT_FLOOR })}
      bodies={bodies}
      light={ON_FLOOR}
      background={ground}
    />
  );
}
