import { ICONS, LATER_ICONS, type AnyIconName, type IconShape } from './icons.ts';

const SHAPES: Readonly<Record<AnyIconName, readonly IconShape[]>> = { ...ICONS, ...LATER_ICONS };

function Shape({ shape }: { shape: IconShape }) {
  switch (shape.kind) {
    case 'path':
      return <path d={shape.d} />;
    case 'circle':
      return <circle cx={shape.cx} cy={shape.cy} r={shape.r} />;
    case 'ellipse':
      return <ellipse cx={shape.cx} cy={shape.cy} rx={shape.rx} ry={shape.ry} />;
    case 'rect':
      return <rect x={shape.x} y={shape.y} width={shape.width} height={shape.height} rx={shape.rx} />;
  }
}

/**
 * Line icon of the own set, centered on (x, y), `size` px wide. The stroke is
 * given in frame pixels (converted to the 48-unit grid), so a big ghost icon
 * keeps a thin line;
 * keep it at 3 px or more (lint: thin strokes vanish after compression).
 */
export function GhostIconView({ icon, x, y, size, color, opacity, strokeWidth }: { icon: AnyIconName; x: number; y: number; size: number; color: string; opacity: number; strokeWidth: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      aria-hidden="true"
      style={{ position: 'absolute', left: x - size / 2, top: y - size / 2, opacity, overflow: 'visible' }}
      fill="none"
      stroke={color}
      strokeWidth={Number(((strokeWidth * 48) / size).toFixed(4))}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {SHAPES[icon].map((shape, i) => (
        <Shape key={i} shape={shape} />
      ))}
    </svg>
  );
}
