import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { bandEntrance } from './band.ts';
import { titleBandEntry, type TitleBandProps } from './manifest.ts';
import { TitleBandView } from './TitleBandView.tsx';

/** text.title-band v1 and v2 (the color of the text without a default). */
export function TitleBand({ props }: { props: TitleBandProps }) {
  const frame = useFrame();
  const entrance = bandEntrance(frame, props.enterFrames);
  return (
    <TitleBandView
      text={props.text}
      y={props.y}
      height={props.height}
      background={useColor(props.background)}
      bandOpacity={props.opacity / 100}
      textColor={useColor(props.textColor)}
      fontFamily={useFontFamily('display')}
      opacity={entrance.opacity}
      dy={entrance.dy}
      mark={{ prop: '/text', place: '/y', maxLines: titleBandEntry.props.text.maxLines }}
    />
  );
}
