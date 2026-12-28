import type { ReactNode } from 'react';
import { ArrowView } from '../../elements/diagram/arrow/Arrow.tsx';
import { CHIP_FACE_V2, chipEntrance } from '../../elements/label/chip/chip.ts';
import { ChipView } from '../../elements/label/chip/ChipView.tsx';
import { HandleView } from '../../elements/label/handle-watermark/HandleWatermark.tsx';
import { leaderProgress } from '../../elements/label/leader-line/geometry.ts';
import { LeaderLineView } from '../../elements/label/leader-line/LeaderLineView.tsx';
import { SpeedBadge } from '../../elements/label/speed-badge/SpeedBadge.tsx';
import { bandEntrance } from '../../elements/text/title-band/band.ts';
import { TitleBandView } from '../../elements/text/title-band/TitleBandView.tsx';
import { CtaEndCard } from '../../elements/ui/cta-end-card/CtaEndCard.tsx';
import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { FrameProvider, useFrameInfo } from '../../runtime/frame-context.tsx';
import { joinPointer } from '../../runtime/text-marks.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import { ACCENT_V1, LABEL_SIZE, ctaStart } from './layout.ts';
import type { CuriosityLabel, CuriosityProps } from './manifest.ts';

/** Re-bases the frame of the children on `at` (the annotation's own entrance frame); nothing is drawn before it. */
function At({ at, children }: { at: number; children: (local: number) => ReactNode }) {
  const info = useFrameInfo();
  const local = info.frame - at;
  if (local < 0) return null;
  return (
    <FrameProvider frame={local} durationInFrames={Math.max(info.durationInFrames - at, 1)} absoluteFrame={info.absoluteFrame} fps={info.fps}>
      {children(local)}
    </FrameProvider>
  );
}

function LabelView({ label, index, accent }: { label: CuriosityLabel; index: number; accent: string }) {
  const fg = useColor('fg');
  const chipBackground = useColor('#1C1C1C');
  const dot = useColor(accent);
  const family = useFontFamily('display');
  // Chips follow label.chip v2 (JetBrains Mono, F5 decision of 14/12/2026); leader labels keep the display font.
  const chipFamily = useFontFamily(CHIP_FACE_V2.font);
  const mark = { prop: joinPointer('/labels', index, 'text'), place: joinPointer('/labels', index, 'x'), maxLines: 1, role: 'secondary' as const };
  return (
    <At at={label.at}>
      {(local) => {
        if (label.kind === 'leader') {
          const progress = leaderProgress(local, 10);
          return (
            <LeaderLineView
              text={label.text}
              anchorX={label.x}
              anchorY={label.y}
              labelX={label.toX ?? label.x + 200}
              labelY={label.toY ?? label.y - 140}
              size={label.size ?? LABEL_SIZE}
              color={fg}
              textColor={fg}
              fontFamily={family}
              line={progress.line}
              textOpacity={progress.text}
              mark={mark}
            />
          );
        }
        const entrance = chipEntrance(local, 6);
        return (
          <ChipView text={label.text} x={label.x} y={label.y} align="center" size={label.size ?? LABEL_SIZE} dotColor={dot} background={chipBackground} textColor={fg} fontFamily={chipFamily} tracking={CHIP_FACE_V2.tracking} opacity={entrance.opacity} dy={entrance.dy} mark={mark} />
        );
      }}
    </At>
  );
}

function TitleBandPart({ band, color }: { band: NonNullable<CuriosityProps['titleBand']>; color: string }) {
  const family = useFontFamily('display');
  const textColor = useColor(band.textColor ?? color);
  const black = useColor('#000000');
  // At frame 0 the band is already there (the hook rule wants content on the first frame); later bands slide in.
  return (
    <At at={band.at}>
      {(local) => {
        const entrance = band.at === 0 ? { opacity: 1, dy: 0 } : bandEntrance(local, 8);
        return (
          <TitleBandView
            text={band.text}
            y={band.y}
            height={190}
            background={black}
            bandOpacity={1}
            textColor={textColor}
            fontFamily={family}
            opacity={entrance.opacity}
            dy={entrance.dy}
            mark={{ prop: '/titleBand/text', place: '/titleBand/y', maxLines: 2 }}
          />
        );
      }}
    </At>
  );
}

/** curiosity.scene v1. */
export function Curiosity({ props, captionVersion = 1 }: { props: CuriosityProps; captionVersion?: number }) {
  const { durationInFrames } = useFrameInfo();
  const family = useFontFamily('display');
  const watermarkColor = useColor('fg');
  const accent = props.accent ?? ACCENT_V1;
  // Black over the yellow of v1; over a brand color, the badge and the card choose by contrast.
  const onAccent = props.accent === undefined ? '#000000' : undefined;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      {props.arrows?.map((arrow, i) => (
        <At key={`a${i}`} at={arrow.at}>
          {(local) => <ArrowViewWithColor arrow={arrow} frame={local} />}
        </At>
      ))}
      {props.labels?.map((label, i) => <LabelView key={`l${i}`} label={label} index={i} accent={accent} />)}
      {props.speedBadge && (
        <At at={props.speedBadge.at}>
          {() => <SpeedBadge props={{ text: props.speedBadge!.text, x: props.speedBadge!.x, y: props.speedBadge!.y, size: 64, background: accent, textColor: onAccent, pop: true }} />}
        </At>
      )}
      {props.titleBand && <TitleBandPart band={props.titleBand} color={props.accent === undefined ? ACCENT_V1 : 'accentHi'} />}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
      {props.cta && (
        <At at={ctaStart(props.cta.at, durationInFrames)}>
          {() => <CtaEndCard props={{ word: props.cta!.word, prefix: props.cta!.prefix, x: 540, y: props.cta!.y, size: 72, background: accent, textColor: onAccent }} />}
        </At>
      )}
      {props.handle !== undefined && (
        <HandleView handle={props.handle} x={540} y={1500} align="center" size={30} opacity={0.65} color={watermarkColor} fontFamily={family} mark={{ prop: '/handle', role: 'decorative', maxLines: 1 }} />
      )}
    </div>
  );
}

/** The arrow color is a prop of the list item; it resolves here (a hook cannot run inside the `map`). */
function ArrowViewWithColor({ arrow, frame }: { arrow: NonNullable<CuriosityProps['arrows']>[number]; frame: number }) {
  return <ArrowView x1={arrow.x1} y1={arrow.y1} x2={arrow.x2} y2={arrow.y2} color={useColor(arrow.color)} thickness={16} drawFrames={10} frame={frame} />;
}

/** curiosity.scene v2: the caption follows text.caption v5. */
export function CuriosityV2({ props }: { props: CuriosityProps }) {
  return <Curiosity props={props} captionVersion={5} />;
}

/** curiosity.scene v3: the caption follows text.caption v7. */
export function CuriosityV3({ props }: { props: CuriosityProps }) {
  return <Curiosity props={props} captionVersion={7} />;
}
