import { CHIP_FACE_V2, chipEntrance } from '../../elements/label/chip/chip.ts';
import { ChipView } from '../../elements/label/chip/ChipView.tsx';
import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame } from '../../runtime/frame-context.tsx';
import { textMark } from '../../runtime/text-marks.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import { REFERENCE_CAPTION_Y } from '../shared/fields.ts';
import type { MythTruthProps } from './myth-truth.manifest.ts';
import { Statement } from './Statement.tsx';
import { MYTH_ROWS, mythRowsAbove, riseIn, STORY_TEXT_INSET, stampLabel, stampState, statementSize, type MythRows } from './timing.ts';

/** Verdict colors, readable on black and over a dimmed B-roll (>= 5:1 on #0A0A0A). */
export const STAMP_COLORS = { myth: '#FF3B3B', truth: '#2EF07A' } as const;
/** Tilt of the stamp, the way a rubber stamp lands. */
const STAMP_TILT_DEG = -5;

/** story.myth-truth v1. */
export function MythTruth({ props, captionVersion = 1, rows = MYTH_ROWS }: { props: MythTruthProps; captionVersion?: number; rows?: MythRows }) {
  const frame = useFrame();
  const family = useFontFamily('display');
  // Chips follow label.chip v2 (JetBrains Mono, F5 decision of 14/12/2026).
  const chipFamily = useFontFamily(CHIP_FACE_V2.font);
  const white = useColor('fg');
  const chipBackground = useColor('#1C1C1C');
  const stampColor = useColor(STAMP_COLORS[props.verdict]);
  const stampFill = useColor('#000000');
  const stamp = stampState(frame, props.stampAt);
  const explanation = riseIn(frame, props.stampAt + 8);
  const chip = chipEntrance(frame, 6);
  const label = stampLabel(props.verdict, props.stampText);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      <ChipView text="Mito ou verdade?" x={540} y={rows.chip} align="center" size={34} dotColor={stampColor} background={chipBackground} textColor={white} fontFamily={chipFamily} tracking={CHIP_FACE_V2.tracking} opacity={chip.opacity} dy={chip.dy} mark={{ prop: '/claim', maxLines: 1, role: 'secondary' }} />
      <div style={{ position: 'absolute', left: STORY_TEXT_INSET, right: STORY_TEXT_INSET, top: rows.claim, transform: 'translateY(-50%)' }}>
        <Statement source={props.claim} size={Math.round(statementSize(props.claim) * 0.75)} color={white} keywordColor={white} family={family} mark={{ prop: '/claim', maxLines: 4 }} />
      </div>
      {stamp.opacity > 0 && (
        <div
          style={{
            position: 'absolute',
            left: 540,
            top: rows.stamp,
            opacity: stamp.opacity,
            transform: `translate(-50%, -50%) rotate(${STAMP_TILT_DEG}deg) scale(${stamp.scale.toFixed(5)})`,
          }}
        >
          <div
            {...textMark({ prop: '/verdict', place: '/stampAt', maxLines: 1 })}
            style={{
              padding: '0.14em 0.5em 0.2em',
              border: `12px solid ${stampColor}`,
              borderRadius: 28,
              background: stampFill,
              color: stampColor,
              fontFamily: family,
              fontSize: 132,
              fontWeight: 900,
              lineHeight: 1,
              letterSpacing: '0.02em',
              whiteSpace: 'nowrap',
              textTransform: 'uppercase',
            }}
          >
            {label}
          </div>
        </div>
      )}
      {props.explanation !== undefined && (
        <div
          {...textMark({ prop: '/explanation', maxLines: 3, role: 'secondary' })}
          style={{
            position: 'absolute',
            left: STORY_TEXT_INSET,
            right: STORY_TEXT_INSET,
            top: rows.explanation,
            textAlign: 'center',
            color: white,
            fontFamily: family,
            fontSize: 50,
            fontWeight: 700,
            lineHeight: 1.18,
            opacity: explanation.opacity,
            transform: `translateY(calc(-50% + ${explanation.dy.toFixed(3)}px))`,
          }}
        >
          {props.explanation}
        </div>
      )}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
    </div>
  );
}

/** story.myth-truth v2: the caption follows text.caption v5. */
export function MythTruthV2({ props }: { props: MythTruthProps }) {
  return <MythTruth props={props} captionVersion={5} />;
}

/** story.myth-truth v3: the caption follows text.caption v7. */
export function MythTruthV3({ props }: { props: MythTruthProps }) {
  return <MythTruth props={props} captionVersion={7} />;
}

/** story.myth-truth v4: with a caption, the scene goes up to leave its lines free. */
export function MythTruthV4({ props }: { props: MythTruthProps }) {
  const { mode, y } = props.caption;
  return <MythTruth props={props} captionVersion={7} rows={mode === 'none' ? MYTH_ROWS : mythRowsAbove(y ?? REFERENCE_CAPTION_Y)} />;
}
