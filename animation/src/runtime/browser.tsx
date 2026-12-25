/**
 * Browser wiring of the runtime: the DOM operations behind `RuntimeHost`.
 * Used by the bundle entry (renderer, headless-shell over file://).
 *
 * Why the frame is stable when seek resolves:
 * - `flushSync(() => root.render(...))` commits the React tree synchronously;
 * - fonts were loaded with FontFace before the first frame, so text never
 *   swaps family later;
 * - every image was decoded before ready, and any <img> that appears in a new
 *   frame is decoded before seek resolves;
 * - reading layout (getBoundingClientRect) forces style and layout now, so the
 *   capture that follows (beginFrame or captureScreenshot) only has to paint.
 * Nothing here waits for requestAnimationFrame or timers: with beginFrame
 * control they do not fire between captures.
 */

import { flushSync } from 'react-dom';
import { createRoot, type Root } from 'react-dom/client';
import type { ResolvedComposition } from '../composition/types.ts';
import { createLottieAdapter, createWaapiAdapter } from './adapters.ts';
import { assertSupported, Composition, type ComponentRegistry } from './composition.tsx';
import { RuntimeErrorCode, runtimeError, type BootAsset, type BootFont, type ClipforgeBoot, type ClipforgeRuntime } from './contract.ts';
import type { RenderEnvironment } from './environment.tsx';
import { createRuntime, readBoot, type RuntimeHost } from './lifecycle.ts';

export interface BrowserRuntimeOptions {
  components: ComponentRegistry;
  /** Brand id -> token colors, from the brands compiled into the bundle. */
  brandColors: Readonly<Record<string, Readonly<Record<string, string>>>>;
  /** Element the composition is mounted into. */
  container: HTMLElement;
}

export function environmentFromBoot(boot: ClipforgeBoot, colors: Readonly<Record<string, string>>): RenderEnvironment {
  const fonts: Record<string, string> = {};
  for (const font of boot.fonts) fonts[font.token] = font.family;
  return boot.background === 'transparent' ? { colors, fonts, assets: boot.assets, transparent: true } : { colors, fonts, assets: boot.assets };
}

export function installBrowserRuntime(win: Window, options: BrowserRuntimeOptions): ClipforgeRuntime {
  const doc = win.document;
  const bootValue = win.__clipforgeBoot;
  const boot = readBoot(bootValue);
  let root: Root | null = null;
  // Decoded images are kept referenced for the page lifetime so their decoded
  // bitmaps stay in the image cache used by the <img> elements.
  const decodedImages: HTMLImageElement[] = [];
  const settledImages = new WeakSet<HTMLImageElement>();

  const colors = typeof boot === 'string' ? undefined : options.brandColors[boot.composition.brand];
  // Overlay mode: the entry page paints html/body black; clear them so only the composition draws.
  if (typeof boot !== 'string' && boot.background === 'transparent') {
    doc.documentElement.style.background = 'transparent';
    doc.body.style.background = 'transparent';
  }
  // The page is written in the size of the vertical; the frame is the one of the composition.
  if (typeof boot !== 'string') {
    const size = { width: `${boot.composition.width}px`, height: `${boot.composition.height}px` };
    for (const element of [doc.documentElement, doc.body, options.container]) Object.assign(element.style, size);
  }
  const render = (composition: ResolvedComposition, environment: RenderEnvironment, frame: number) => {
    if (!root) root = createRoot(options.container);
    const target = root;
    flushSync(() => {
      target.render(<Composition composition={composition} frame={frame} environment={environment} components={options.components} />);
    });
  };

  const host: RuntimeHost = {
    async loadFont(font: BootFont) {
      const face = new FontFace(font.family, `url("${font.url.replace(/"/g, '%22')}")`, {
        weight: font.weight,
        style: font.style,
      });
      await face.load();
      doc.fonts.add(face);
    },
    async decodeImage(_id: string, asset: BootAsset) {
      const image = new Image();
      image.decoding = 'sync';
      image.src = asset.url;
      await image.decode();
      decodedImages.push(image);
    },
    checkSupported(composition) {
      assertSupported(composition, options.components, colors);
    },
    mount(frame) {
      if (typeof boot === 'string' || !colors) throw runtimeError(RuntimeErrorCode.bootMissing, 'boot inválido');
      render(boot.composition, environmentFromBoot(boot, colors), frame);
    },
    commit(frame) {
      if (typeof boot === 'string' || !colors) throw runtimeError(RuntimeErrorCode.bootMissing, 'boot inválido');
      render(boot.composition, environmentFromBoot(boot, colors), frame);
    },
    adapters: typeof boot === 'string' ? [] : [createWaapiAdapter(doc, boot.composition.fps), createLottieAdapter()],
    async settle() {
      const fresh = Array.from(doc.images).filter((img) => !settledImages.has(img));
      await Promise.all(
        fresh.map(async (img) => {
          try {
            await img.decode();
          } catch (error) {
            throw runtimeError(RuntimeErrorCode.assetLoadFailed, `${img.currentSrc || img.src}: ${String(error)}`);
          }
          settledImages.add(img);
        }),
      );
      // Synchronous style + layout flush: the capture only needs to paint.
      doc.documentElement.getBoundingClientRect();
    },
  };

  return createRuntime(bootValue, host);
}
