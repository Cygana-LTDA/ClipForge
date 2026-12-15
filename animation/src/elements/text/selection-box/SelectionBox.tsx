import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { selectionReveal } from './geometry.ts';
import { selectionBoxEntry, type SelectionBoxProps } from './manifest.ts';
import { SelectionOutline } from './SelectionOutline.tsx';

/** text.selection-box v1. */
export function SelectionBox({ props }: { props: SelectionBoxProps }) {
  const frame = useFrame();
  const color = useColor(props.color);
  const background = useColor('bg');
  // Tag text in fg: bg on the brand accent can miss the 4.5:1 minimum (Pixel red on black is ~3.1:1).
  const tagText = useColor('fg');
  const family = useFontFamily('body');
  const reveal = selectionReveal(frame, props.enterFrames);
  if (!reveal.visible) return null;
  return (
    <div style={{ position: 'absolute', left: props.x, top: props.y, width: props.width, height: props.height }}>
      <SelectionOutline color={color} pad={props.pad} scale={reveal.scale} opacity={reveal.opacity} handles={props.handles} handleFill={background} />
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
            fontSize: 24,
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
