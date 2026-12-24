import { useMemo, type ReactNode } from 'react';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { cameraTransform, compareLayout, fitCamera, labeledLayout, pullBackCamera, toScreen } from '../geo/scale-compare.ts';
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
/** Part of the box the whole row takes at the end. */
const ROW_FRACTION = 0.94;

/**
 * Horizontal: every country has its label, the smallest too, so the row opens to fit them. The width is estimated from
 * the number of letters (upper case, bold), because the layout cannot wait for a measurement; a long one takes two lines.
 */
const WIDE = { size: 44, letter: 0.74, space: 28, lineHeight: 1.15, top: 14 } as const;

function wideLabels(labels: readonly (string | undefined)[], rowWidth: number): { widths: number[]; lines: number } {
  const most = rowWidth / labels.length - WIDE.space;
  const natural = labels.map((label) => (label ? label.length * WIDE.letter * WIDE.size + WIDE.space : 0));
  return { widths: natural.map((width) => Math.min(width, most)), lines: natural.some((width) => width > most) ? 2 : 1 };
}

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
  const { horizontal, width: screenWidth, textArea } = useScreen();
  const rowWidth = (box.right - box.left) * ROW_FRACTION;
  const wide = horizontal ? wideLabels(props.items.map((i) => i.label), rowWidth) : null;
  const labelRoom = wide ? WIDE.top + Math.ceil(wide.lines * WIDE.size * WIDE.lineHeight) : LABEL_ROOM;
  const shapesBox = { ...box, bottom: box.bottom - labelRoom };
  const widthsKey = wide?.widths.join(',');
  const layout = useMemo(
    () => (widthsKey === undefined ? compareLayout(codesKey.split(',')) : labeledLayout(codesKey.split(','), widthsKey.split(',').map(Number), rowWidth, (shapesBox.bottom - shapesBox.top) * ROW_FRACTION)),
    [codesKey, widthsKey, rowWidth, shapesBox.top, shapesBox.bottom],
  );
  // Horizontal: the large ones come in from the edge of the screen, not from an invisible line at the margin.
  const clip = horizontal
    ? { ...box, left: box.left <= textArea.left ? 0 : box.left, top: box.top <= textArea.top ? 0 : box.top, right: box.right >= textArea.right ? screenWidth : box.right }
    : box;
  const smallest = layout.shapes[0];
  const start = fitCamera(smallest.bounds, shapesBox, props.startFraction);
  const end = fitCamera(layout.row, shapesBox, ROW_FRACTION);
  const zoom = pullBackZoom(frame, props.holdFrames, props.pullFrames, start.zoom, end.zoom);
  const camera = pullBackCamera(start, end, zoom);
  return (
    <>
      <FullFrameSvg>
        <defs>
          <BoxClip id={clipId} box={clip} />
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
        if (wide) {
          const width = wide.widths[shape.index];
          // Only with its country whole and centered under it: pushed to the side, it would run over the next label.
          if (left < box.left || right > box.right || top < box.top - 1 || center - width / 2 < box.left || center + width / 2 > box.right) return null;
          return (
            <div
              key={shape.index}
              {...textMark({ prop: `/items/${shape.index}/label`, role: 'secondary', maxLines: 2 })}
              style={{ position: 'absolute', left: center - width / 2, top: bottom + WIDE.top, width, textAlign: 'center', fontFamily: family, fontSize: WIDE.size, fontWeight: 700, lineHeight: WIDE.lineHeight, color: fg, textTransform: 'uppercase', letterSpacing: '0.04em' }}
            >
              {label}
            </div>
          );
        }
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
