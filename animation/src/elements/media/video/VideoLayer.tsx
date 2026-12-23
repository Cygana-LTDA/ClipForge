import { useColor } from '../../../runtime/environment.tsx';
import { MediaBox, VideoPicture } from '../MediaView.tsx';
import type { VideoProps } from './manifest.ts';

/** media.video v1. */
export function VideoLayer({ props }: { props: VideoProps }) {
  const background = useColor(props.background);
  return (
    <MediaBox name="vídeo" rect={props} background={background} dim={props.dim}>
      <VideoPicture assetId={props.asset} startSeconds={props.startSeconds} loop={props.loop} fit={props.fit} focusX={props.focusX} focusY={props.focusY} />
    </MediaBox>
  );
}
