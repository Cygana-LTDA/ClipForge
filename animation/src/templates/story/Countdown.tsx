import { NumberBadge } from '../../elements/text/number-badge/NumberBadge.tsx';
import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame } from '../../runtime/frame-context.tsx';
import { textMark } from '../../runtime/text-marks.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import type { CountdownProps } from './countdown.manifest.ts';
import { riseIn, STORY_TEXT_INSET, statementSize } from './timing.ts';

const BADGE_Y = 600;
const BADGE_SIZE = 300;
const TITLE_Y = 920;
const DETAIL_Y = 1130;

/** story.countdown v1. */
export function Countdown({ props, captionVersion = 1 }: { props: CountdownProps; captionVersion?: number }) {
  const frame = useFrame();
  const family = useFontFamily('display');
  const white = useColor('fg');
  const title = riseIn(frame, 6);
  const detail = riseIn(frame, 14);
  const textBox = { position: 'absolute', left: STORY_TEXT_INSET, right: STORY_TEXT_INSET, textAlign: 'center', fontFamily: family, color: white } as const;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      <NumberBadge props={{ text: props.rank, background: 'accent', textColor: 'fg', shape: 'circle', size: BADGE_SIZE, pop: true, x: 540, y: BADGE_Y }} />
      <div
        {...textMark({ prop: '/title', place: '/title', maxLines: 2 })}
        style={{ ...textBox, top: TITLE_Y, fontSize: statementSize(props.title), fontWeight: 900, lineHeight: 1.08, opacity: title.opacity, transform: `translateY(calc(-50% + ${title.dy.toFixed(3)}px))` }}
      >
        {props.title}
      </div>
      {props.detail !== undefined && (
        <div
          {...textMark({ prop: '/detail', maxLines: 3, role: 'secondary' })}
          style={{ ...textBox, top: DETAIL_Y, fontSize: 46, fontWeight: 600, lineHeight: 1.2, opacity: detail.opacity, transform: `translateY(calc(-50% + ${detail.dy.toFixed(3)}px))` }}
        >
          {props.detail}
        </div>
      )}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
    </div>
  );
}

/** story.countdown v2: the caption follows text.caption v5. */
export function CountdownV2({ props }: { props: CountdownProps }) {
  return <Countdown props={props} captionVersion={5} />;
}

/** story.countdown v3: the caption follows text.caption v7. */
export function CountdownV3({ props }: { props: CountdownProps }) {
  return <Countdown props={props} captionVersion={7} />;
}
