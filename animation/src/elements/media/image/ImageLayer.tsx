import { useAssetUrl, useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { interpolate } from '../../../time/interpolate.ts';
import { MediaBox, Picture } from '../MediaView.tsx';
import type { ImageProps } from './manifest.ts';

/** Opacity of the fade-in (0 frames = always opaque). Pure; exported for tests. */
export function fadeOpacity(frame: number, fadeFrames: number): number {
  return fadeFrames <= 0 ? 1 : interpolate(frame, [0, fadeFrames], [0, 1]);
}

/** media.image v1. */
export function ImageLayer({ props }: { props: ImageProps }) {
  const frame = useFrame();
  const url = useAssetUrl(props.asset);
  const background = useColor(props.background);
  return (
    <MediaBox name="imagem" rect={props} background={background} dim={props.dim} opacity={fadeOpacity(frame, props.fadeFrames)}>
      <Picture url={url} fit={props.fit} focusX={props.focusX} focusY={props.focusY} />
    </MediaBox>
  );
}
