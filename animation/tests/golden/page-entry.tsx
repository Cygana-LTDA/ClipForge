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

interface ReviewBoot {
  composition: ResolvedComposition;
  family: string;
  fontUrl: string;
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
const environment = { colors: brand.colors, fonts: { display: boot.family, body: boot.family }, assets: {} };
const container = document.getElementById('root');
if (!container) throw new Error('#root ausente');
const root = createRoot(container);

async function loadFont(): Promise<void> {
  const face = new FontFace(boot.family, `url("${boot.fontUrl}")`, { weight: '100 900', style: 'normal' });
  await face.load();
  document.fonts.add(face);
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
