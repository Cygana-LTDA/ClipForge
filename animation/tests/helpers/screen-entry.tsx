// What tests/horizontal.test.ts needs of the runtime with JSX: compiled by helpers/bundle.ts.
import { renderToStaticMarkup } from 'react-dom/server';
import { FullFrameGuard } from '../../src/elements/diagram/StrokeLayer.tsx';
import { FrameProvider } from '../../src/runtime/frame-context.tsx';
import { ScreenProvider, screenOf, useScreen, type Screen } from '../../src/runtime/screen.tsx';

type Size = { width: number; height: number };

export { screenOf };

/** What an element reads; with no size, outside of any composition. */
export function readScreen(size?: Size): Screen {
  let seen: Screen | undefined;
  const Probe = () => {
    seen = useScreen();
    return null;
  };
  renderToStaticMarkup(size ? <ScreenProvider width={size.width} height={size.height}><Probe /></ScreenProvider> : <Probe />);
  return seen!;
}

export const guardMarkup = ({ width, height }: Size) =>
  renderToStaticMarkup(
    <ScreenProvider width={width} height={height}>
      <FrameProvider frame={3} absoluteFrame={3} durationInFrames={9} fps={30}>
        <FullFrameGuard />
      </FrameProvider>
    </ScreenProvider>,
  );
