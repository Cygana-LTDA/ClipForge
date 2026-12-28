import { useAssetUrl, useColor } from '../../../runtime/environment.tsx';
import { CameraPicture, KenBurnsPicture, MediaBox } from '../MediaView.tsx';
import type { KenBurnsProps, KenBurnsPropsV2 } from './manifest.ts';

/** media.ken-burns v1. */
export function KenBurns({ props }: { props: KenBurnsProps }) {
  const url = useAssetUrl(props.asset);
  const background = useColor(props.background ?? 'bg');
  return (
    <MediaBox name="imagem" rect={props} background={background} dim={props.dim}>
      <KenBurnsPicture url={url} rect={props} fit={props.fit} focusX={props.focusX} focusY={props.focusY} params={props} />
    </MediaBox>
  );
}

/** media.ken-burns v2. */
export function KenBurnsV2({ props }: { props: KenBurnsPropsV2 }) {
  const url = useAssetUrl(props.asset);
  const background = useColor(props.background ?? 'bg');
  const { focusX, focusY } = props;
  const params = { ...props, fromX: props.fromX ?? focusX, toX: props.toX ?? focusX, fromY: props.fromY ?? focusY, toY: props.toY ?? focusY };
  // The two of the horizontal already went from edge to edge in v1.
  const Shot = props.fit === 'whole' || props.fit === 'travel' ? KenBurnsPicture : CameraPicture;
  return (
    <MediaBox name="imagem" rect={props} background={props.background === undefined ? undefined : background} dim={props.dim}>
      <Shot url={url} rect={props} fit={props.fit} focusX={focusX} focusY={focusY} params={params} />
    </MediaBox>
  );
}
