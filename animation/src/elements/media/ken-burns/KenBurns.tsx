import { useAssetUrl, useColor } from '../../../runtime/environment.tsx';
import { KenBurnsPicture, MediaBox } from '../MediaView.tsx';
import type { KenBurnsProps } from './manifest.ts';

/** media.ken-burns v1. */
export function KenBurns({ props }: { props: KenBurnsProps }) {
  const url = useAssetUrl(props.asset);
  const background = useColor(props.background);
  return (
    <MediaBox name="imagem" rect={props} background={background} dim={props.dim}>
      <KenBurnsPicture url={url} rect={props} fit={props.fit} focusX={props.focusX} focusY={props.focusY} params={props} />
    </MediaBox>
  );
}
