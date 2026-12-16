import type { Shape } from './rig/body.ts';

/**
 * Paints a rig display list (rig/body.ts) as SVG children. The parent owns the
 * <svg>: a full-frame SVG must end with the frame guard (StrokeLayer.tsx) so
 * Chromium re-rasters the whole frame and both seek orders give the same pixels.
 * `gradientId` names the radial gradient of the soft shadows (<ShadowGradient>).
 */
export function CharacterShapes({ shapes, gradientId }: { shapes: readonly Shape[]; gradientId: string }) {
  return (
    <>
      {shapes.map((shape, i) => {
        if (shape.kind === 'shadow') {
          return <ellipse key={i} cx={r(shape.cx)} cy={r(shape.cy)} rx={r(shape.rx)} ry={r(shape.ry)} fill={`url(#${gradientId})`} opacity={r(shape.opacity)} />;
        }
        if (shape.kind === 'fill') {
          return <path key={i} d={shape.d} fill={shape.color} opacity={shape.opacity} fillRule={shape.evenOdd ? 'evenodd' : undefined} />;
        }
        return (
          <g key={i}>
            <clipPath id={shape.id}>
              <path d={shape.d} />
            </clipPath>
            <g clipPath={`url(#${shape.id})`}>
              {shape.layers.map((layer, j) => (
                <path key={j} d={layer.d} fill={layer.color} />
              ))}
            </g>
          </g>
        );
      })}
    </>
  );
}

/** Radial gradient of the contact and cast shadows: the brand's dark color fading out. */
export function ShadowGradient({ id, color }: { id: string; color: string }) {
  return (
    <radialGradient id={id} cx="50%" cy="50%" r="50%">
      <stop offset="0%" stopColor={color} stopOpacity={0.95} />
      <stop offset="55%" stopColor={color} stopOpacity={0.55} />
      <stop offset="100%" stopColor={color} stopOpacity={0} />
    </radialGradient>
  );
}

const r = (v: number) => Math.round(v * 100) / 100;
