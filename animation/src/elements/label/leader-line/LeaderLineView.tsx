import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { LEADER_DOT_RADIUS, LEADER_STROKE, leaderLength, leaderSide, leaderTextPlacement } from './geometry.ts';

export interface LeaderLineViewProps {
  text: string;
  anchorX: number;
  anchorY: number;
  labelX: number;
  labelY: number;
  size: number;
  color: string;
  textColor: string;
  fontFamily: string;
  /** 0..1 */
  line: number;
  /** 0..1 */
  textOpacity: number;
  mark?: TextMark;
}

/** Dot, self-drawing guide line (stroke-dashoffset as a function of the frame) and uppercase label. */
export function LeaderLineView({ text, anchorX, anchorY, labelX, labelY, size, color, textColor, fontFamily, line, textOpacity, mark }: LeaderLineViewProps) {
  const { width, height } = useScreen();
  const length = leaderLength(anchorX, anchorY, labelX, labelY);
  const place = leaderTextPlacement(leaderSide(anchorX, anchorY, labelX, labelY), labelX, labelY);
  return (
    <>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
        <circle cx={anchorX} cy={anchorY} r={LEADER_DOT_RADIUS} fill={color} />
        {length > 0 && line > 0 && (
          <line
            x1={anchorX}
            y1={anchorY}
            x2={labelX}
            y2={labelY}
            stroke={color}
            strokeWidth={LEADER_STROKE}
            strokeLinecap="round"
            strokeDasharray={length.toFixed(3)}
            strokeDashoffset={(length * (1 - line)).toFixed(3)}
          />
        )}
      </svg>
      {textOpacity > 0 && (
        <div
          {...textMark(mark)}
          style={{
            position: 'absolute',
            left: place.left,
            top: place.top,
            transform: place.transform,
            color: textColor,
            fontFamily,
            fontSize: size,
            fontWeight: 700,
            lineHeight: 1.1,
            letterSpacing: '0.18em',
            whiteSpace: 'nowrap',
            opacity: textOpacity,
          }}
        >
          {text.trim().toUpperCase()}
        </div>
      )}
    </>
  );
}
