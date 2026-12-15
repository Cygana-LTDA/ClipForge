// Browser page of the golden-frame harness (tests/golden/run.ts), bundled as
// an IIFE. It mirrors what the runtime bundle does for one frame (FontFace
// load, flushSync commit, image decode, layout read) with the bare
// <Composition>, which provides data[] itself. Test-only: never shipped; the
// real renderer path is checked with render/cli.mjs (profile frame).
import { flushSync } from 'react-dom';
import { createRoot } from 'react-dom/client';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { brands } from '../../src/brand/index.ts';
import { components } from '../../src/catalog/components.ts';
import { Composition } from '../../src/runtime/composition.tsx';
import type { RenderEnvironment } from '../../src/runtime/environment.tsx';

interface ReviewBoot {
  composition: ResolvedComposition;
  /** Every font of the brand (display, body, hand, mono...), like the renderer's boot.fonts. */
  fonts: { token: string; family: string; url: string; weight: string; style: string }[];
  /** Image assets by file URL and video assets with their pre-extracted frames (F5 examples). */
  assets: RenderEnvironment['assets'];
}

declare global {
  interface Window {
    __reviewBoot: ReviewBoot;
    __review: { ready: Promise<void>; seek(frame: number): Promise<void> };
  }
}

const boot = window.__reviewBoot;
const brand = brands.find((b) => b.id === boot.composition.brand);
if (!brand) throw new Error(`marca ${boot.composition.brand}`);
const environment = { colors: brand.colors, fonts: Object.fromEntries(boot.fonts.map((font) => [font.token, font.family])), assets: boot.assets };
const container = document.getElementById('root');
if (!container) throw new Error('#root ausente');
const root = createRoot(container);

async function loadFont(): Promise<void> {
  for (const font of boot.fonts) {
    const face = new FontFace(font.family, `url("${font.url}")`, { weight: font.weight, style: font.style as FontFaceDescriptors['style'] });
    await face.load();
    document.fonts.add(face);
  }
}

window.__review = {
  ready: loadFont(),
  async seek(frame: number) {
    await window.__review.ready;
    flushSync(() => {
      root.render(<Composition composition={boot.composition} frame={frame} environment={environment} components={components} />);
    });
    await Promise.all(Array.from(document.images).map((img) => img.decode()));
    document.documentElement.getBoundingClientRect();
  },
};
