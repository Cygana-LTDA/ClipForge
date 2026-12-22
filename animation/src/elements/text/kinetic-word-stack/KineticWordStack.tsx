import { useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { COLUMN } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { fitSize, KERNING_OFF } from '../shared/glyphs.ts';
import type { KineticWordStackProps } from './manifest.ts';

const LINE_HEIGHT = 1.08;

/** text.kinetic-word-stack v1. */
export function KineticWordStack({ props }: { props: KineticWordStackProps }) {
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const emphasisColor = useColor(props.emphasisColor ?? useSurface().accent);
  const part = useGesture();
  const count = props.words.length;
  const cued = (props.cueWords?.length ?? 0) > 0;
  const cues = useCues(count, props.cueWords, 0);
  const column = COLUMN[props.align];
  const size = props.words.reduce((max, word) => fitSize(face, word, column.width, max), props.size);
  const height = Math.round(size * LINE_HEIGHT);
  return (
    <>
      <div style={{ position: 'absolute', left: column.left, top: props.y - (height * count) / 2, width: column.width, textAlign: props.align, fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, ...KERNING_OFF }}>
        {props.words.map((word, index) => (
          <div
            key={index}
            {...textMark({ prop: `/words/${index}`, place: '/y', maxLines: 1 })}
            // Spoken words follow the speech; without cues the order and the stagger are the brand's.
            style={{ color: index === props.emphasis ? emphasisColor : color, whiteSpace: 'nowrap', ...part(index, count, { exit: props.exit, ...(cued ? { start: cues[index] } : {}) }) }}
          >
            {word}
          </div>
        ))}
      </div>
      <FullFrameGuard />
    </>
  );
}
