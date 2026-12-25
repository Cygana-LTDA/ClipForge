// chrome-headless-shell command-line flags (docs/index.html#animacao-render-input,
// "Navegador"; F0 evidence in skills/clipforge-animation-benchmarks/references/render-results.md).
// Pure: the list built here is also recorded in environment.flags, so two
// renders with the same inputs record the same flags.

import { VERTICAL } from './format.mjs';

// Network egress the browser starts by itself (component updates, DNS
// prefetch, pings) goes to a dead proxy. The page's own requests are handled by
// CDP Fetch interception (browser.mjs); the two layers cover each other's gaps.
const NETWORK_ARGS = [
  '--disable-background-networking',
  '--disable-component-update',
  '--disable-domain-reliability',
  '--no-pings',
  '--dns-prefetch-disable',
  '--proxy-server=127.0.0.1:9',
  '--proxy-bypass-list=<-loopback>',
];

const baseArgs = layout => [
  // The runtime page is file:// and loads fonts, assets and its bundle from
  // other file:// folders. Chromium blocks that by default; the allow-list in
  // the Fetch handler is what limits which files are reachable.
  '--allow-file-access-from-files',
  ...NETWORK_ARGS,
  '--window-size=' + layout.width + ',' + layout.height,
  '--hide-scrollbars',
  '--mute-audio',
  // Deterministic compositing, as HyperFrames does: no off-main-thread
  // animation or scrolling and no checkerboarded/incremental image decode.
  '--disable-threaded-animation',
  '--disable-threaded-scrolling',
  '--disable-checker-imaging',
  '--disable-image-animation-resync',
  // Grayscale text antialiasing. Without it build 159 draws subpixel (LCD)
  // colour fringes on text, wrong for video that is scaled and chroma
  // subsampled (F0 item 2/3).
  '--disable-lcd-text',
  // Skia Graphite (on by default with the GPU flags in build 159) made every
  // capture take 1.3-2 s at 1080x1920 and made the heavy scene
  // non-deterministic; Ganesh captures in 30-50 ms with identical hashes
  // (F0 item 2). Kept in software mode too so the flag set only differs in the
  // GPU part. Puppeteer merges this --disable-features with its own list.
  '--disable-features=SkiaGraphite',
];

// GPU path (F0 item 1): without these flags the headless-shell falls back to
// WARP (CPU). D3D11 ANGLE + GPU raster put the work on the discrete adapter.
const GPU_ARGS = ['--use-angle=d3d11', '--enable-gpu-rasterization', '--ignore-gpu-blocklist'];

// CPU-only path for machines without a usable GPU (§5): software raster and
// compositing, no GPU flags at all.
const SOFTWARE_ARGS = ['--disable-gpu', '--disable-gpu-compositing'];

export const BEGIN_FRAME_ARGS = ['--enable-begin-frame-control', '--run-all-compositor-stages-before-draw'];

// `adapterLuid` is "HighPart,LowPart" in DECIMAL as read from DXGI. Chromium
// rejects the hex form ("0x0,0x14ce9") silently and turns the GPU off
// entirely; validate.mjs already refuses it, this only passes it through.
export function chromiumArgs({ gpuMode, adapterLuid = null, beginFrame, deviceScaleFactor = 1, layout = VERTICAL }) {
  const args = baseArgs(layout);
  if (gpuMode === 'gpu') {
    args.push(...GPU_ARGS);
    if (adapterLuid) args.push('--use-adapter-luid=' + adapterLuid);
  } else if (gpuMode === 'software') {
    args.push(...SOFTWARE_ARGS);
  } else {
    throw new Error('Modo de GPU desconhecido: ' + gpuMode);
  }
  if (beginFrame) args.push(...BEGIN_FRAME_ARGS);
  // HeadlessExperimental.beginFrame screenshots ignore the deviceScaleFactor of
  // Emulation.setDeviceMetricsOverride (F0 measured 1080x1920 out at 2/3), so
  // the draft scale is forced at launch. captureScreenshot honours the
  // emulation and the flag is harmless there; the contract always passes it in
  // the draft so both methods record the same flag.
  if (deviceScaleFactor !== 1) args.push('--force-device-scale-factor=' + deviceScaleFactor.toFixed(7));
  return args;
}
