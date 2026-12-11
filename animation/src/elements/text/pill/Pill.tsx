import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { pillEntry, type PillProps } from './manifest.ts';
import { PillView } from './PillView.tsx';

/** text.pill v1 — static; no time dependence. */
export function Pill({ props }: { props: PillProps }) {
  const background = useColor(props.background);
  const textColor = useColor(props.textColor);
  const family = useFontFamily('display');
  const width = Math.round((1080 * props.widthPercent) / 100);
  return <PillView text={props.text} icon={props.icon} y={props.y} width={width} height={props.height} background={background} textColor={textColor} fontFamily={family} mark={{ prop: '/text', maxLines: pillEntry.props.text.maxLines }} />;
}
