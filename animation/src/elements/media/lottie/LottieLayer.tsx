import { useLayoutEffect, useRef } from 'react';
import { useAsset } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { LottiePlayer, lottieTiming } from '../../../runtime/lottie-player.ts';
import { MediaBox } from '../MediaView.tsx';
import { lottieFrame } from './logic.ts';
import type { LottieProps } from './manifest.ts';

/**
 * media.lottie v1. The player writes its SVG in a host div that React leaves empty. Both effects run inside the
 * commit (flushSync), so the frame is placed before anyone can look at it; the picture depends only on the frame and
 * the props, never on the frames shown before.
 */
export function LottieLayer({ props }: { props: LottieProps }) {
  const frame = useFrame();
  const { data } = useAsset(props.asset);
  if (data === undefined) throw new Error(`runtime.render_failed: o Lottie ${props.asset} chegou sem a animação (boot.assets[].data)`);
  const host = useRef<HTMLDivElement>(null);
  const player = useRef<LottiePlayer | null>(null);
  useLayoutEffect(() => {
    const created = new LottiePlayer(host.current as HTMLDivElement, data, props.fit);
    player.current = created;
    return () => {
      player.current = null;
      created.destroy();
    };
  }, [data, props.fit]);
  const position = lottieFrame(frame, lottieTiming(data), props);
  // No dependency list on purpose: it also runs after the effect above rebuilt the player.
  useLayoutEffect(() => player.current?.seek(position));
  return (
    <MediaBox name="animação" rect={props} dim={0}>
      <div ref={host} style={{ width: '100%', height: '100%' }} />
    </MediaBox>
  );
}
