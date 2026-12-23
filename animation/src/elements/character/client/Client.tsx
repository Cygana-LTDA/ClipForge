import { useContext, useLayoutEffect, useRef } from 'react';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { headMark } from '../../../runtime/object-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { linesOf, type ClientProps } from './manifest.ts';
import { CAST, frameOf, inDrawing, paint, paintShadow, scaleOf, shadowFrame } from './paint.ts';
import { StandingPlaceContext } from './place.ts';
import { beatAt, moodTimeline, mouthAt } from './timeline.ts';

/** character.client v1 to v3: the versions differ in who they offer and, from v3 on, in the language of the speech. */
export function Client({ props }: { props: ClientProps }) {
  const { frame, absoluteFrame, fps } = useFrameInfo();
  const words = useNarrationWords();
  const hosted = useContext(StandingPlaceContext);
  const ref = useRef<HTMLCanvasElement>(null);
  const rimColor = useColor(props.rim ?? 'fg');
  const lines = linesOf(props);
  const starts = useCues(lines.length, lines.map(({ from }) => from), 0);
  const lasts = useCues(lines.length, lines.map(({ to }) => to), 0);
  const changes = useCues(props.moods?.length ?? 0, props.moods?.map(({ atWord }) => atWord), 0);
  const spoken = lines.map((line, i) => {
    if (line.to < line.from) throw new Error(`runtime.render_failed: fala que termina na palavra ${line.to}, antes da ${line.from}`);
    const last = words.find((word) => word.index === line.to);
    return { start: starts[i], end: lasts[i] + (last ? last.endFrame - last.startFrame : 0) };
  });
  const moods = moodTimeline([{ at: 0, mood: props.mood }, ...(props.moods ?? []).map(({ mood }, i) => ({ at: changes[i], mood }))], spoken);

  const place = {
    x: hosted?.feet.x ?? props.x,
    y: hosted?.feet.y ?? props.y,
    scale: scaleOf(props.who, hosted?.height ?? props.height, hosted?.room),
    left: props.faces === 'left',
    ...(props.rim ? { rim: rimColor } : {}),
  };
  const laid = hosted?.pass === 'shadow' ? hosted.shadow : undefined;
  const box = laid ? shadowFrame(place, laid) : frameOf(place);

  // Inside flushSync, so the frame is painted before the renderer captures it (as in texture.grain).
  useLayoutEffect(() => {
    const c = ref.current?.getContext('2d', { willReadFrequently: true });
    if (!c) return;
    const moment = { moods, frame, fps, mouth: mouthAt(words, lines, absoluteFrame, props.lang), beat: beatAt(words, lines, absoluteFrame), graphite: props.graphite, ...(hosted?.reach ? { reach: { ...inDrawing(place, hosted.reach), amount: hosted.reach.amount } } : {}) };
    if (laid) paintShadow(c, props.who, moment, place, laid);
    else paint(c, props.who, moment, place);
  });

  if (laid && !props.shadow) return null;
  const s = place.scale;
  const back = place.left ? 1 : -1;
  return (
    <>
      {props.shadow && !hosted && (
        <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'hidden' }}>
          <g fill="#000000" fillOpacity={0.18}>
            <ellipse cx={place.x + back * 14 * s} cy={place.y - s} rx={82 * s} ry={11 * s} />
            <ellipse cx={place.x + back * 34 * s} cy={place.y + 2 * s} rx={104 * s} ry={15 * s} />
          </g>
        </svg>
      )}
      <canvas {...(laid ? {} : headMark(box, place, CAST[props.who].tall * s))} ref={ref} width={box.width} height={box.height} aria-hidden="true" style={{ position: 'absolute', left: box.left, top: box.top }} />
      <FullFrameGuard />
    </>
  );
}
