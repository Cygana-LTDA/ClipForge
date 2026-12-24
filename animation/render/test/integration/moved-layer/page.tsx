// The runtime page (src/entry/runtime.tsx) with two more elements, for moved-layer.test.mjs only: never published.
import { brands } from '../../../../src/brand/index.ts';
import { components } from '../../../../src/catalog/components.ts';
import { FullFrameGuard } from '../../../../src/elements/diagram/StrokeLayer.tsx';
import { installBrowserRuntime } from '../../../../src/runtime/browser.tsx';
import type { CatalogComponent } from '../../../../src/runtime/composition.tsx';
import { useFrame } from '../../../../src/runtime/frame-context.tsx';
import { HostedLayer } from '../../../../src/runtime/hosted-layers.tsx';

const STOPS_AT = 36;
const RESTS_AT = 50;

/**
 * `test.move`: hosts a layer that moves, grows, turns and is at 50%, all at once. Straight lines on purpose: every frame
 * lands on fractions of a pixel. Then it holds the pose, and at last it is at rest, with no style at all.
 * No `will-change`: with it the pixels keep the scale of an earlier frame (37,190 px different, 24/12/2026).
 */
const Move: CatalogComponent<{ content: string; x: number; y: number }> = ({ props }) => {
  const frame = useFrame();
  const t = Math.min(frame, STOPS_AT);
  const moved = {
    opacity: 0.5,
    transformOrigin: `${props.x}px ${props.y}px`,
    transform: `translate(${(-61.7 + 2.413 * t).toFixed(3)}px, ${(38.3 - 1.271 * t).toFixed(3)}px) rotate(${(-23.5 + 1.097 * t).toFixed(3)}deg) scale(${(0.62 + 0.0144 * t).toFixed(5)})`,
  };
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, ...(frame < RESTS_AT && moved) }}>
        <HostedLayer id={props.content} />
      </div>
      <FullFrameGuard />
    </>
  );
};
Move.hosts = (props) => [props.content];

/** `test.bare`: strokes with no guard of their own, as data.ghost-icon, and a small box that redraws only part of them. */
const Bare: CatalogComponent<object> = () => {
  const frame = useFrame();
  return (
    <>
      <div style={{ position: 'absolute', left: 200 + 7 * frame, top: 380 + 3 * frame, width: 61, height: 47, background: '#c33' }} />
      <svg width={1080} height={1920} style={{ position: 'absolute', left: 0, top: 0 }}>
        <path d="M90 260L930 1540M120 1500C400 200 700 1700 980 300" fill="none" stroke="#fff" strokeWidth={5} />
      </svg>
    </>
  );
};

window.__clipforge = installBrowserRuntime(window, {
  components: { ...components, elements: { ...components.elements, 'test.move@1': Move, 'test.bare@1': Bare } },
  brandColors: Object.fromEntries(brands.map((brand) => [brand.id, brand.colors])),
  container: document.getElementById('root')!,
});
