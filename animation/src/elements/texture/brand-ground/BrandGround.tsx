import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { alphaHex } from '../../shared/card.tsx';
import { CELL, glowCenter } from './logic.ts';
import type { BrandGroundProps } from './manifest.ts';
import { PATTERNS } from './patterns.tsx';

const FULL = { position: 'absolute', left: 0, top: 0, width: 1080, height: 1920 } as const;
/** White at 6%: a cell that lights where the next item enters. */
const LIT_CELL = `#FFFFFF${alphaHex(0.06)}`;

/** texture.brand-ground v1: everything not in the props comes from `look.ground` of the kit. */
export function BrandGround({ props }: { props: BrandGroundProps }) {
  const { ground } = useBrand().look;
  const { frame, durationInFrames } = useFrameInfo();
  const bg = useColor('bg');
  const glowColor = useColor(props.glowColor ?? ground.glow.color);
  const corner = props.glowCorner === 'brand' ? ground.glow.corner : props.glowCorner;
  const radius = props.glowRadius ?? ground.glow.radius;
  const alpha = props.glowAlpha ?? ground.glow.alpha;
  const progress = durationInFrames <= 1 ? 0 : frame / (durationInFrames - 1);
  const center = corner === 'none' ? null : glowCenter(corner, props.drift, progress);

  return (
    <div style={{ ...FULL, overflow: 'hidden', background: bg }}>
      {center && (
        <div
          style={{
            ...FULL,
            // Three stops instead of two: a straight fade to zero shows a visible rim in 8 bits.
            background: `radial-gradient(circle ${radius}px at ${center.x.toFixed(2)}px ${center.y.toFixed(2)}px, ${glowColor}${alphaHex(alpha)} 0%, ${glowColor}${alphaHex(alpha * 0.38)} 45%, ${glowColor}00 100%)`,
          }}
        />
      )}
      {ground.topLight > 0 && <div style={{ ...FULL, height: 760, background: `linear-gradient(180deg, #FFFFFF${alphaHex(ground.topLight)} 0%, #FFFFFF00 100%)` }} />}
      {PATTERNS[props.pattern === 'brand' ? ground.pattern : props.pattern](ground.lineAlpha, progress)}
      {(props.cells ?? []).map((cell, i) =>
        frame < cell.at ? null : (
          <div key={i} style={{ position: 'absolute', left: cell.column * CELL, top: cell.row * CELL, width: CELL, height: CELL, background: LIT_CELL }} />
        ),
      )}
      <FullFrameGuard />
    </div>
  );
}
