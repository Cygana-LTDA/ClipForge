import { useMemo, type ReactNode } from 'react';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { cameraTransform, compareLayout, fitCamera, pullBackCamera, toScreen } from '../geo/scale-compare.ts';
import { BoxClip, FullFrameSvg, useSvgId } from '../MapCommon.tsx';
import { boxOf } from '../shared-props.ts';
import { pullBackZoom } from '../timing.ts';
import type { ScaleCompareProps } from './manifest.ts';

const LABEL_SIZE = 32;
const LABEL_WIDTH = 300;
/** A label shows only when its shape is at least this wide on screen (a dot-sized country gets none). */
const LABEL_MIN_SHAPE_PX = 60;
/** Room kept under the row for the labels, inside the box. */
const LABEL_ROOM = 64;

function ItemColor({ value, children }: { value: string; children: (color: string) => ReactNode }) {
  return <>{children(useColor(value))}</>;
}

/** data.scale-compare v1 — same scale for every country; the camera pulls back from the smallest. */
export function ScaleCompare({ props }: { props: ScaleCompareProps }) {
  const frame = useFrame();
  const box = boxOf(props);
  const fg = useColor('fg');
  const family = useFontFamily('display');
  const clipId = useSvgId('scale-compare-clip');
  const codesKey = props.items.map((i) => i.code.toUpperCase()).join(',');
  const layout = useMemo(() => compareLayout(codesKey.split(',')), [codesKey]);
  const shapesBox = { ...box, bottom: box.bottom - LABEL_ROOM };
  const smallest = layout.shapes[0];
  const start = fitCamera(smallest.bounds, shapesBox, props.startFraction);
  const end = fitCamera(layout.row, shapesBox, 0.94);
  const zoom = pullBackZoom(frame, props.holdFrames, props.pullFrames, start.zoom, end.zoom);
  const camera = pullBackCamera(start, end, zoom);
  return (
    <>
      <FullFrameSvg>
        <defs>
          <BoxClip id={clipId} box={box} />
        </defs>
        <g clipPath={`url(#${clipId})`}>
          <g transform={cameraTransform(camera, shapesBox)}>
            {layout.shapes.map((shape) => (
              <ItemColor key={shape.index} value={props.items[shape.index].color}>
                {(color) => <path d={shape.d} fill={color} />}
              </ItemColor>
            ))}
          </g>
        </g>
      </FullFrameSvg>
      {layout.shapes.map((shape) => {
        const label = props.items[shape.index].label;
        if (!label) return null;
        const [left, top] = toScreen(camera, shapesBox, shape.bounds.left, shape.bounds.top);
        const [right, bottom] = toScreen(camera, shapesBox, shape.bounds.right, shape.bounds.bottom);
        const center = (left + right) / 2;
        const visible = right - left >= LABEL_MIN_SHAPE_PX && left >= box.left && right <= box.right && top >= box.top - 1;
        if (!visible) return null;
        const x = Math.min(box.right - LABEL_WIDTH / 2, Math.max(box.left + LABEL_WIDTH / 2, center));
        const y = Math.min(box.bottom - LABEL_SIZE * 1.4, bottom + 14);
        return (
          <div
            key={shape.index}
            {...textMark({ prop: `/items/${shape.index}/label`, role: 'secondary', maxLines: 1 })}
            style={{ position: 'absolute', left: x - LABEL_WIDTH / 2, top: y, width: LABEL_WIDTH, textAlign: 'center', fontFamily: family, fontSize: LABEL_SIZE, fontWeight: 700, lineHeight: 1.2, color: fg, whiteSpace: 'nowrap', textTransform: 'uppercase', letterSpacing: '0.06em' }}
          >
            {label}
          </div>
        );
      })}
    </>
  );
}
