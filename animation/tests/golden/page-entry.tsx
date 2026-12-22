// Browser page of the golden-frame harness (tests/golden/run.ts), bundled as
// an IIFE. It mirrors what the runtime bundle does for one frame (FontFace
// load, image assets decoded before the first seek, flushSync commit, image
// decode, layout read) with the bare <Composition>, which provides data[]
// itself. Test-only: never shipped; the real renderer path is checked with
// render/cli.mjs (profile frame).
import { flushSync } from 'react-dom';
import { createRoot } from 'react-dom/client';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { brands } from '../../src/brand/index.ts';
import { components } from '../../src/catalog/components.ts';
import { createLottieAdapter } from '../../src/runtime/adapters.ts';
import { Composition } from '../../src/runtime/composition.tsx';
import type { RenderEnvironment } from '../../src/runtime/environment.tsx';

interface ReviewBoot {
  composition: ResolvedComposition;
  /** Every font of the brand (display, body, hand, mono...), like the renderer's boot.fonts. */
  fonts: { token: string; family: string; url: string; weight: string; style: string }[];
  /** Image assets by file URL and video assets with their pre-extracted frames (F5 examples). */
  assets: RenderEnvironment['assets'];
}

/**
 * When the images of a frame are decoded relative to the live compositor's first raster of them (run.ts "decode
 * order" check). `normal` is what the runtime does; the other two force each side of the race the live page has
 * (this page is captured with Page.captureScreenshot, so frames keep being drawn while a seek is pending, unlike the
 * renderer's beginFrame capture):
 * - `raster-first`: the new images load and are drawn by a few live frames before `decode()` is asked;
 * - `decode-first`: the root is hidden until every image is decoded, so nothing draws them earlier (what beginFrame
 *   gives the renderer: no frame is drawn between captures).
 */
type DecodeOrder = 'normal' | 'raster-first' | 'decode-first';

declare global {
  interface Window {
    __reviewBoot: ReviewBoot;
    __review: { ready: Promise<void>; seek(frame: number, order?: DecodeOrder): Promise<void> };
  }
}

const boot = window.__reviewBoot;
const brand = brands.find((b) => b.id === boot.composition.brand);
if (!brand) throw new Error(`marca ${boot.composition.brand}`);
const environment = { colors: brand.colors, fonts: Object.fromEntries(boot.fonts.map((font) => [font.token, font.family])), assets: boot.assets };
const container = document.getElementById('root');
if (!container) throw new Error('#root ausente');
const root = createRoot(container);
const lottie = createLottieAdapter();

async function loadFont(): Promise<void> {
  for (const font of boot.fonts) {
    const face = new FontFace(font.family, `url("${font.url}")`, { weight: font.weight, style: font.style as FontFaceDescriptors['style'] });
    await face.load();
    document.fonts.add(face);
  }
}

// Kept referenced for the page lifetime, like `decodedImages` in src/runtime/browser.tsx.
const decodedImages: HTMLImageElement[] = [];

/**
 * Every image asset decoded at its natural size before the first seek: step 2 of the runtime's `ready`
 * (src/runtime/lifecycle.ts). Without it this page drew a JPEG shown below half its size in two ways (flow-handoff
 * frames 800/834, the logo at 0.1×; max 4 levels on the logo only): when the live compositor rastered the new <img>
 * before the seek's `decode()` reached it, Chromium decoded the JPEG straight at the reduced size (libjpeg scaled
 * decode); when the full-size decode came first, it downscaled that one. The renderer always has the full-size decode
 * (its `ready`), so the second is the product's pixel; with this step the page draws it whatever the timing. Video
 * frames are not decoded here (one file per frame, as in the runtime); the decode order check of run.ts covers them.
 */
async function decodeImages(): Promise<void> {
  const images = Object.entries(boot.assets)
    .filter(([, asset]) => asset.kind === 'image')
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  await Promise.all(
    images.map(async ([, asset]) => {
      const image = new Image();
      image.decoding = 'sync';
      image.src = asset.url;
      await image.decode();
      decodedImages.push(image);
    }),
  );
}

function loaded(img: HTMLImageElement): Promise<unknown> {
  if (img.complete) return Promise.resolve();
  return new Promise((resolve) => {
    img.addEventListener('load', resolve, { once: true });
    img.addEventListener('error', resolve, { once: true });
  });
}

// Test page only (src/ never waits on rAF): a few live frames so the compositor commits and rasters what changed.
function liveFrames(count: number): Promise<void> {
  return new Promise((resolve) => {
    const step = (left: number) => (left === 0 ? resolve() : requestAnimationFrame(() => step(left - 1)));
    step(count);
  });
}

const ready = (async () => {
  await loadFont();
  await decodeImages();
})();

window.__review = {
  ready,
  async seek(frame: number, order: DecodeOrder = 'normal') {
    await ready;
    if (order === 'decode-first') container.style.visibility = 'hidden';
    flushSync(() => {
      root.render(<Composition composition={boot.composition} frame={frame} environment={environment} components={components} />);
    });
    const images = Array.from(document.images);
    if (order === 'raster-first') {
      await Promise.all(images.map(loaded));
      await liveFrames(4);
    }
    await Promise.all(images.map((img) => img.decode()));
    // Like the runtime (browser.tsx): the images embedded in a Lottie are SVG <image>, outside document.images.
    await lottie.seek(frame);
    if (order === 'decode-first') container.style.visibility = '';
    document.documentElement.getBoundingClientRect();
  },
};
