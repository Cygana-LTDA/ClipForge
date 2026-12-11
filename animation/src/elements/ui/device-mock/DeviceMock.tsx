import { useAssetUrl, useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { deviceEntrance, screenTextColor } from './geometry.ts';
import { DeviceView, type DeviceViewProps } from './DeviceView.tsx';
import { deviceMockEntry, type DeviceMockProps } from './manifest.ts';

/** Resolves the asset URL in its own component, so the hook runs only when the prop exists. */
function WithImage({ id, view }: { id: string; view: Omit<DeviceViewProps, 'imageUrl'> }) {
  return <DeviceView {...view} imageUrl={useAssetUrl(id)} />;
}

/** Device frame with an optional image (shared by ui.device-mock and the tech-stage template). */
export function Device({ image, ...view }: Omit<DeviceViewProps, 'imageUrl'> & { image?: string }) {
  return image !== undefined ? <WithImage id={image} view={view} /> : <DeviceView {...view} />;
}

/** ui.device-mock v1. */
export function DeviceMock({ props }: { props: DeviceMockProps }) {
  const frame = useFrame();
  const entrance = deviceEntrance(frame, props.enterFrames);
  const screenColor = useColor(props.screenColor);
  return (
    <Device
      kind={props.kind}
      x={props.x}
      bottom={props.bottom}
      width={props.width}
      image={props.image}
      screenColor={screenColor}
      screenText={props.screenText}
      frameColor={useColor(props.frameColor)}
      textColor={screenTextColor(screenColor)}
      fontFamily={useFontFamily('display')}
      opacity={entrance.opacity}
      dy={entrance.dy}
      mark={{ prop: '/screenText', maxLines: deviceMockEntry.props.screenText.maxLines }}
    />
  );
}
