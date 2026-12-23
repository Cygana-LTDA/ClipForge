import { useContext, useId, type ReactNode } from 'react';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { StandingPlaceContext } from '../client/place.ts';
import { drawEye, eyeBox, shadowOf, TALL, type EyeMoment, type Shape } from './drawing.ts';
import type { EyeProps } from './manifest.ts';
import { eyeAt, poseTimeline } from './timeline.ts';

function Shapes({ shapes, color, id }: { shapes: readonly Shape[]; color: string; id: string }): ReactNode {
  return shapes.map((shape, i) => {
    switch (shape.kind) {
      case 'fill':
        return <path key={i} d={shape.d} fill={color} />;
      case 'dot':
        return <ellipse key={i} cx={shape.x} cy={shape.y} rx={shape.rx} ry={shape.ry} fill={color} />;
      case 'line':
        return <path key={i} d={shape.d} fill="none" stroke={color} strokeWidth={shape.width} strokeLinejoin="miter" />;
      case 'ring':
        return <circle key={i} cx={shape.x} cy={shape.y} r={shape.r} fill="none" stroke={color} strokeWidth={shape.width} />;
      case 'group': {
        const inside = <Shapes shapes={shape.shapes} color={color} id={`${id}-${i}`} />;
        if (shape.clip === undefined) return <g key={i} transform={shape.move}>{inside}</g>;
        return (
          <g key={i}>
            <clipPath id={`${id}-${i}`}>
              <path d={shape.clip} />
            </clipPath>
            <g clipPath={`url(#${id}-${i})`}>{inside}</g>
          </g>
        );
      }
    }
  });
}

/** The rim is the figure once more behind itself, moved to the light (left and up), units of the drawing. */
const RIM = { x: -2.2, y: -2.8 } as const;

/** character.eye v1. */
export function Eye({ props }: { props: EyeProps }) {
  const { frame, absoluteFrame, fps } = useFrameInfo();
  const words = useNarrationWords();
  const hosted = useContext(StandingPlaceContext);
  const id = `eye${useId().replace(/[^\w-]/gu, '')}`;
  const color = useColor(props.color);
  const rim = useColor(props.rim ?? 'fg');
  // Out of a scene: darker than a light ground, lighter than a dark one.
  const cast = useColor('fg');
  const lines = props.lines ?? [];
  const starts = useCues(lines.length, lines.map(({ fromWord }) => fromWord), 0);
  const lasts = useCues(lines.length, lines.map(({ toWord }) => toWord), 0);
  const changes = useCues(props.poses?.length ?? 0, props.poses?.map(({ atWord }) => atWord), 0);
  const spoken = lines.map(({ fromWord, toWord, pose }, i) => {
    if (toWord < fromWord) throw new Error(`runtime.render_failed: fala que termina na palavra ${toWord}, antes da ${fromWord}`);
    const last = words.find((word) => word.index === toWord);
    return { start: starts[i], end: lasts[i] + (last ? last.endFrame - last.startFrame : 0), pose };
  });
  const timeline = poseTimeline([{ at: 0, pose: props.pose }, ...(props.poses ?? []).map(({ pose }, i) => ({ at: changes[i], pose }))], spoken);

  const feet = hosted?.feet ?? { x: props.x, y: props.y };
  const tall = hosted ? Math.min(hosted.height, hosted.room ?? hosted.height) : props.height;
  const scale = tall / TALL;
  const side = props.faces === 'left' ? -1 : 1;
  const reach = hosted?.reach && { x: ((hosted.reach.x - feet.x) / scale) * side, y: (hosted.reach.y - feet.y) / scale, amount: hosted.reach.amount };
  const moment: EyeMoment = { ...eyeAt(timeline, frame, fps, { words, lines: lines.map(({ fromWord, toWord }) => ({ from: fromWord, to: toWord })), absolute: absoluteFrame }), ...(reach ? { reach } : {}) };
  const place = `translate(${feet.x.toFixed(2)} ${feet.y.toFixed(2)}) scale(${(scale * side).toFixed(5)} ${scale.toFixed(5)})`;

  // The scene draws its shadow first, with the ones of the objects, and the figure in its turn.
  const [casts, figure] = [props.shadow && hosted?.pass !== 'figure', hosted?.pass !== 'shadow'];
  const shadow = shadowOf(moment);
  const shapes = figure ? drawEye(moment) : [];
  const eye = eyeBox(moment);
  const mark = figure && objectMark({ name: 'olho do personagem', key: true, box: { x: feet.x + eye.x * scale * side - (eye.width / 2) * scale, y: feet.y + eye.y * scale, width: eye.width * scale, height: eye.height * scale } });
  return (
    <>
      <svg {...mark} width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'hidden' }}>
        <g transform={place}>
          {casts && <ellipse cx={shadow.x} cy={0} rx={shadow.rx} ry={shadow.ry} fill={hosted?.shadow.color ?? cast} fillOpacity={hosted ? 1 : 0.14} />}
          {figure && props.rim && (
            <g transform={`translate(${RIM.x * side} ${RIM.y})`}>
              <Shapes shapes={shapes} color={rim} id={`${id}r`} />
            </g>
          )}
          <Shapes shapes={shapes} color={color} id={id} />
        </g>
      </svg>
      <FullFrameGuard />
    </>
  );
}
