// The runtime page (src/entry/runtime.tsx) with one more element, for moved-layer.test.mjs only: never published.
import { brands } from '../../../../src/brand/index.ts';
import { components } from '../../../../src/catalog/components.ts';
import { installBrowserRuntime } from '../../../../src/runtime/browser.tsx';
import { FullFrameGuard } from '../../../../src/elements/diagram/StrokeLayer.tsx';
import { moveStyle } from '../../../../src/elements/motion/move/logic.ts';
import type { CatalogComponent } from '../../../../src/runtime/composition.tsx';
import { useFrame } from '../../../../src/runtime/frame-context.tsx';
import { HostedLayer } from '../../../../src/runtime/hosted-layers.tsx';
import { useScreen } from '../../../../src/runtime/screen.tsx';

const STROKES = {
  vertical: 'M90 260L930 1540M120 1500C400 200 700 1700 980 300',
  horizontal: 'M120 140L1760 960M160 940C620 60 1240 1060 1780 120',
};

/** `test.bare`: strokes with no guard of their own, as data.ghost-icon, and a small box that redraws only part of them. */
const Bare: CatalogComponent<object> = () => {
  const frame = useFrame();
  const { format, width, height } = useScreen();
  return (
    <>
      <div style={{ position: 'absolute', left: 200 + 7 * frame, top: 380 + 3 * frame, width: 61, height: 47, background: '#c33' }} />
      <svg width={width} height={height} style={{ position: 'absolute', left: 0, top: 0 }}>
        <path d={STROKES[format]} fill="none" stroke="#fff" strokeWidth={5} />
      </svg>
    </>
  );
};

/**
 * `test.group`: layers of three kinds drawn as one thing that walks, grows and turns, and can be see-through as a whole.
 */
const Group: CatalogComponent<{ layers: string[]; pivotX: number; pivotY: number; opacity: number; rest: number }> = ({ props }) => {
  const left = Math.max(0, props.rest - useFrame()) / props.rest;
  const pose = { x: -91.7 * left, y: 53.3 * left, rotation: -27.5 * left, scale: 1 - 0.38 * left, opacity: left === 0 ? 1 : props.opacity };
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, ...moveStyle(pose, props.pivotX, props.pivotY) }}>
        {props.layers.map((id) => <HostedLayer key={id} id={id} />)}
      </div>
      <FullFrameGuard />
    </>
  );
};
Group.hosts = (props) => props.layers;

window.__clipforge = installBrowserRuntime(window, {
  components: { ...components, elements: { ...components.elements, 'test.bare@1': Bare, 'test.group@1': Group } },
  brandColors: Object.fromEntries(brands.map((brand) => [brand.id, brand.colors])),
  container: document.getElementById('root')!,
});
