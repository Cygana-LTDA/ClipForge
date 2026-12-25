import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFillOn, useTextOn } from '../../text-on.ts';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { repaintKey } from '../shared/repaint.ts';
import { selectionReveal } from './geometry.ts';
import { selectionBoxEntry, type SelectionBoxProps } from './manifest.ts';
import { SelectionOutline } from './SelectionOutline.tsx';

function Box({ props, tagText }: { props: SelectionBoxProps; tagText: string }) {
  const frame = useFrame();
  const color = useFillOn(props.color);
  const background = useColor('bg');
  const family = useFontFamily('body');
  const { horizontal } = useScreen();
  const reveal = selectionReveal(frame, props.enterFrames);
  if (!reveal.visible) return null;
  return (
    <div style={{ position: 'absolute', left: props.x, top: props.y, width: props.width, height: props.height }}>
      <SelectionOutline key={repaintKey(horizontal, reveal.scale, reveal.opacity)} color={color} pad={props.pad} scale={reveal.scale} opacity={reveal.opacity} handles={props.handles} handleFill={background} />
      {props.tag !== undefined && (
        <div
          {...textMark({ prop: '/tag', role: 'secondary', maxLines: selectionBoxEntry.props.tag.maxLines })}
          style={{
            position: 'absolute',
            left: -props.pad,
            bottom: `calc(100% + ${props.pad + 10}px)`,
            padding: '4px 10px',
            background: color,
            color: tagText,
            fontFamily: family,
            fontSize: horizontal ? 40 : 24,
            fontWeight: 700,
            lineHeight: 1.1,
            whiteSpace: 'nowrap',
            opacity: reveal.opacity,
          }}
        >
          {props.tag}
        </div>
      )}
    </div>
  );
}

/** text.selection-box v1: tag text in fg, because bg on the brand accent can miss the 4.5:1 minimum (Pixel red on black is ~3.1:1). */
export function SelectionBox({ props }: { props: SelectionBoxProps }) {
  return <Box props={props} tagText={useColor('fg')} />;
}

/** text.selection-box v2. */
export function SelectionBoxV2({ props }: { props: SelectionBoxProps }) {
  return <Box props={props} tagText={useTextOn(useFillOn(props.color), undefined)} />;
}
