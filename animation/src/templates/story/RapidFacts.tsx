import { CHIP_FACE_V2, chipEntrance } from '../../elements/label/chip/chip.ts';
import { ChipView } from '../../elements/label/chip/ChipView.tsx';
import { KenBurnsPicture, MediaBox, FULL_RECT } from '../../elements/media/MediaView.tsx';
import { KEN_BURNS_DEFAULTS } from '../../elements/media/motion.ts';
import { useAssetUrl, useColor, useFontFamily } from '../../runtime/environment.tsx';
import { Sequence, useFrame, useFrameInfo } from '../../runtime/frame-context.tsx';
import { textMark, joinPointer } from '../../runtime/text-marks.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import type { RapidFact, RapidFactsProps } from './rapid-facts.manifest.ts';
import { factSlots, riseIn, STORY_TEXT_INSET, statementSize } from './timing.ts';

const CHIP_Y = 420;
const FACT_Y = 900;

/** The fact's own image with a Ken Burns over its block (the frame is the block's, via <Sequence>). */
function FactImage({ asset }: { asset: string }) {
  const url = useAssetUrl(asset);
  return (
    <MediaBox rect={FULL_RECT} dim={40}>
      <KenBurnsPicture url={url} rect={FULL_RECT} fit="cover" focusX={50} focusY={50} params={KEN_BURNS_DEFAULTS} />
    </MediaBox>
  );
}

function FactBlock({ fact, index, count, dotColor }: { fact: RapidFact; index: number; count: number; dotColor: string }) {
  const frame = useFrame();
  const family = useFontFamily('display');
  // Chips follow label.chip v2 (JetBrains Mono, F5 decision of 14/12/2026).
  const chipFamily = useFontFamily(CHIP_FACE_V2.font);
  const white = useColor('fg');
  const chipBackground = useColor('#1C1C1C');
  const dot = useColor(dotColor);
  const chip = chipEntrance(frame, 6);
  const text = riseIn(frame, 4);
  return (
    <>
      {fact.image !== undefined && <FactImage asset={fact.image} />}
      <ChipView text={`Fato ${index + 1}/${count}`} x={540} y={CHIP_Y} align="center" size={34} dotColor={dot} background={chipBackground} textColor={white} fontFamily={chipFamily} tracking={CHIP_FACE_V2.tracking} opacity={chip.opacity} dy={chip.dy} mark={{ prop: joinPointer('/facts', index, 'text'), maxLines: 1, role: 'secondary' }} />
      <div
        {...textMark({ prop: joinPointer('/facts', index, 'text'), maxLines: 4 })}
        style={{
          position: 'absolute',
          left: STORY_TEXT_INSET,
          right: STORY_TEXT_INSET,
          top: FACT_Y,
          textAlign: 'center',
          color: white,
          fontFamily: family,
          fontSize: Math.round(statementSize(fact.text) * 0.8),
          fontWeight: 900,
          lineHeight: 1.1,
          opacity: text.opacity,
          transform: `translateY(calc(-50% + ${text.dy.toFixed(3)}px))`,
        }}
      >
        {fact.text}
      </div>
    </>
  );
}

/** story.rapid-facts v1. */
export function RapidFacts({ props, captionVersion = 1 }: { props: RapidFactsProps; captionVersion?: number }) {
  const { durationInFrames } = useFrameInfo();
  const slots = factSlots(durationInFrames, props.facts.length);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      {props.facts.map((fact, index) => (
        <Sequence key={index} from={slots[index].from} durationInFrames={slots[index].durationInFrames}>
          <FactBlock fact={fact} index={index} count={props.facts.length} dotColor={props.dotColor ?? '#FFD60A'} />
        </Sequence>
      ))}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
    </div>
  );
}

/** story.rapid-facts v2: the caption follows text.caption v5. */
export function RapidFactsV2({ props }: { props: RapidFactsProps }) {
  return <RapidFacts props={props} captionVersion={5} />;
}

/** story.rapid-facts v3: the caption follows text.caption v7. */
export function RapidFactsV3({ props }: { props: RapidFactsProps }) {
  return <RapidFacts props={props} captionVersion={7} />;
}
