import { useMemo, type CSSProperties } from 'react';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { copyFrame, resolvePattern, type PatternCopy } from '../../../time/pattern.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import type { PatternProps } from './manifest.ts';

/**
 * motion.pattern v1. What keeps a frame equal whatever was drawn before it is the same as in motion.move: the guard on every
 * frame and no `will-change`.
 */
export function Pattern({ props }: { props: PatternProps }) {
  const pattern = useMemo(() => {
    const { pattern: found, issues } = resolvePattern(props.rule);
    if (!found) throw new Error(`runtime.render_failed: ${issues.map((issue) => issue.message).join(' ')}`);
    return found;
  }, [props.rule]);
  return (
    <>
      {pattern.copies.map((copy) =>
        copy.hidden ? null : (
          <div key={copy.index} data-cf-copy={copy.index} style={copyStyle(copy, props)}>
            <HostedLayer id={props.content} clock={(frame) => copyFrame(pattern, copy, frame)} />
          </div>
        ),
      )}
      <FullFrameGuard />
    </>
  );
}

Pattern.hosts = (props: PatternProps) => [props.content];

/** Decimals are fixed, so the text is the same on every machine. In its own place a copy gets no transform, as in moveStyle. */
export function copyStyle({ x, y, scale, rotation }: PatternCopy, { anchorX, anchorY }: Pick<PatternProps, 'anchorX' | 'anchorY'>): CSSProperties {
  const [dx, dy, turn] = [x - anchorX, y - anchorY, rotation].map((value) => value.toFixed(3));
  const size = scale.toFixed(5);
  const moved = Number(dx) !== 0 || Number(dy) !== 0 || Number(turn) % 360 !== 0 || Number(size) !== 1;
  return {
    position: 'absolute',
    inset: 0,
    ...(moved && { transform: `translate(${dx}px, ${dy}px) rotate(${turn}deg) scale(${size})`, transformOrigin: `${anchorX}px ${anchorY}px` }),
  };
}
