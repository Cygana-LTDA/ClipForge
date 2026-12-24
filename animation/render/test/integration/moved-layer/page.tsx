// The runtime page (src/entry/runtime.tsx) with one more element, for moved-layer.test.mjs only: never published.
import { brands } from '../../../../src/brand/index.ts';
import { components } from '../../../../src/catalog/components.ts';
import { installBrowserRuntime } from '../../../../src/runtime/browser.tsx';
import type { CatalogComponent } from '../../../../src/runtime/composition.tsx';
import { useFrame } from '../../../../src/runtime/frame-context.tsx';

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
  components: { ...components, elements: { ...components.elements, 'test.bare@1': Bare } },
  brandColors: Object.fromEntries(brands.map((brand) => [brand.id, brand.colors])),
  container: document.getElementById('root')!,
});
