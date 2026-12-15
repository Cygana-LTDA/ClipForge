// chrome-headless-shell launch and capture helpers for the F0 benchmarks.
// Not pure (spawns the browser), so it has no unit tests; the pure pieces live
// in gpu.mjs, ranges.mjs and stats.mjs.
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';
import { BROWSER_BUILD_ID, SCENES_DIR, browserManifestPath } from './config.mjs';

export const WIDTH = 1080;
export const HEIGHT = 1920;

// Network: the page may only load file:// and data: URLs. Two layers, because
// either alone has gaps: a dead proxy stops any http(s)/ws egress the browser
// itself starts (component updates, DNS prefetch), and Fetch interception fails
// every non-file request the page makes (§3 "Rede e fontes externas").
const BASE_ARGS = [
  '--allow-file-access-from-files',
  '--disable-background-networking',
  '--disable-component-update',
  '--disable-domain-reliability',
  '--no-pings',
  '--dns-prefetch-disable',
  '--proxy-server=127.0.0.1:9',
  '--proxy-bypass-list=<-loopback>',
  '--window-size=' + WIDTH + ',' + HEIGHT,
  // Deterministic compositing, as HyperFrames does: no off-main-thread animation
  // or scrolling and no checkerboarded/incremental image decode.
  '--disable-threaded-animation',
  '--disable-threaded-scrolling',
  '--disable-checker-imaging',
  '--disable-image-animation-resync',
  // Grayscale text antialiasing. Without it build 159 draws subpixel (LCD)
  // colour fringes on text, which are wrong for video (the frame is scaled and
  // chroma-subsampled) and made JPEG chroma look worse than it is (item 3).
  '--disable-lcd-text',
];

const GPU_FLAGS_FROM_DOC = ['--use-angle=d3d11', '--enable-gpu-rasterization', '--ignore-gpu-blocklist'];
// Skia Graphite (on by default with the flags above in build 159) made every
// screenshot/beginFrame capture take ~1 s at 1080x1920 on the RX 9060 XT;
// Ganesh captures the same frame in ~60 ms (references/render-results.md,
// item 2). Puppeteer merges this --disable-features with its own list.
const GPU_ARGS = [...GPU_FLAGS_FROM_DOC, '--disable-features=SkiaGraphite'];
export const BEGIN_FRAME_ARGS = ['--enable-begin-frame-control', '--run-all-compositor-stages-before-draw'];

// Named flag sets compared in item 1 and item 5. `luidArg` is the
// --use-adapter-luid switch built from DXGI (gpu.mjs chromiumLuidArg).
export function flagSet(name, { luidArg } = {}) {
  switch (name) {
    case 'default': return [];
    case 'gpu': return [...GPU_ARGS];
    // The doc's flags alone (Graphite on), kept to reproduce the slow path.
    case 'gpu-graphite': return [...GPU_FLAGS_FROM_DOC];
    case 'gpu-luid':
      if (!luidArg) throw new Error('gpu-luid precisa do LUID do adaptador.');
      return [...GPU_ARGS, luidArg];
    // CPU-only path: software raster and software compositing (§5: the engine
    // needs a CPU path that works on other machines).
    case 'software': return ['--disable-gpu', '--disable-gpu-compositing'];
    // WebGL through SwiftShader, only to identify that renderer string.
    case 'swiftshader': return ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
    default: throw new Error('Conjunto de flags desconhecido: ' + name);
  }
}

export async function executablePath() {
  const manifest = JSON.parse(await readFile(browserManifestPath(), 'utf8'));
  if (manifest.buildId !== BROWSER_BUILD_ID) throw new Error('browser.json tem ' + manifest.buildId + ', esperado ' + BROWSER_BUILD_ID + '. Rode setup-browser.mjs --apply.');
  if (!existsSync(manifest.executable.path)) throw new Error('chrome-headless-shell ausente: ' + manifest.executable.path);
  return manifest.executable.path;
}

export async function launch({ flags = [], beginFrame = false, deviceScaleFactor = 1 } = {}) {
  const args = [...BASE_ARGS, ...flags, ...(beginFrame ? BEGIN_FRAME_ARGS : [])];
  // beginFrame screenshots ignore Emulation.setDeviceMetricsOverride's scale
  // (measured: 1080x1920 out at dsf 2/3), so the draft scale must be forced at
  // launch. captureScreenshot honours the emulated scale; the flag is harmless there.
  if (deviceScaleFactor !== 1) args.push('--force-device-scale-factor=' + deviceScaleFactor.toFixed(7));
  const browser = await puppeteer.launch({
    executablePath: await executablePath(),
    headless: 'shell',
    pipe: true,
    defaultViewport: null,
    args,
    protocolTimeout: 120_000,
  });
  return { browser, args };
}

export function sceneUrl(scene) {
  const url = pathToFileURL(path.join(SCENES_DIR, 'scene.html'));
  url.searchParams.set('scene', scene);
  return url.href;
}

// Blocks every request that is not file:// or data:. Returns a counter of
// blocked URLs so the run can prove nothing tried to leave the machine.
export async function blockNetwork(session) {
  const blocked = [];
  session.on('Fetch.requestPaused', event => {
    const url = event.request.url;
    if (url.startsWith('file:') || url.startsWith('data:')) {
      session.send('Fetch.continueRequest', { requestId: event.requestId }).catch(() => {});
    } else {
      blocked.push(url);
      session.send('Fetch.failRequest', { requestId: event.requestId, errorReason: 'BlockedByClient' }).catch(() => {});
    }
  });
  await session.send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  return blocked;
}

// Opens a page that is ready to capture. With beginFrame the target is created
// with enableBeginFrameControl, so nothing is drawn until we issue
// HeadlessExperimental.beginFrame; during navigation frames are pumped with
// noDisplayUpdates so layout, fonts and the load event can progress (§6.6:
// "Warm-up com noDisplayUpdates"; rAF never fires in this mode).
export async function openScene(browser, { scene, beginFrame = false, deviceScaleFactor = 1 }) {
  let page;
  if (beginFrame) {
    const browserSession = await browser.target().createCDPSession();
    const { targetId } = await browserSession.send('Target.createTarget', {
      url: 'about:blank', enableBeginFrameControl: true, width: WIDTH, height: HEIGHT,
    });
    const target = await browser.waitForTarget(candidate => candidate._targetId === targetId, { timeout: 30_000 });
    page = await target.page();
  } else {
    page = await browser.newPage();
  }
  const session = await page.createCDPSession();
  await session.send('Emulation.setDeviceMetricsOverride', { width: WIDTH, height: HEIGHT, deviceScaleFactor, mobile: false });
  const blocked = await blockNetwork(session);
  await session.send('Page.enable');
  const started = performance.now();
  let pumps = 0;
  let pumping = beginFrame;
  const pump = (async () => {
    while (pumping) {
      await session.send('HeadlessExperimental.beginFrame', { noDisplayUpdates: true }).catch(() => {});
      pumps++;
      await new Promise(resolve => setTimeout(resolve, 16));
    }
  })();
  try {
    const loaded = new Promise(resolve => session.once('Page.loadEventFired', resolve));
    await session.send('Page.navigate', { url: sceneUrl(scene) });
    await withTimeout(loaded, 60_000, 'load da cena');
    await withTimeout(evaluate(session, 'window.__clipforge.ready.then(() => window.__clipforge.durationFrames)'), 60_000, 'ready da cena');
  } finally {
    pumping = false;
    await pump;
  }
  return { page, session, blocked, warmupMs: performance.now() - started, warmupPumps: pumps };
}

export async function evaluate(session, expression) {
  const result = await session.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error('Erro na página: ' + (result.exceptionDetails.exception?.description ?? result.exceptionDetails.text));
  return result.result.value;
}

export function withTimeout(promise, ms, label) {
  let timer;
  return Promise.race([
    promise.finally(() => clearTimeout(timer)),
    new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('Tempo esgotado: ' + label + ' (' + ms + ' ms)')), ms); }),
  ]);
}

// One capture. `format` is png | jpeg; quality only for jpeg.
// beginFrame: draws exactly one frame and screenshots it in the same call.
// captureScreenshot: the compositor runs freely and the call waits for a fresh frame.
export async function captureFrame(session, { method, format, quality, optimizeForSpeed }) {
  const screenshot = { format };
  if (format === 'jpeg') screenshot.quality = quality;
  if (optimizeForSpeed) screenshot.optimizeForSpeed = true;
  if (method === 'beginFrame') {
    const result = await session.send('HeadlessExperimental.beginFrame', { screenshot });
    return { data: result.screenshotData ?? null, hasDamage: result.hasDamage };
  }
  const result = await session.send('Page.captureScreenshot', { ...screenshot, fromSurface: true, captureBeyondViewport: false });
  return { data: result.data, hasDamage: true };
}

// WebGL identification (item 1). Uses a throwaway canvas in the current page.
export async function webglInfo(session) {
  return evaluate(session, `(() => {
    const out = {};
    for (const kind of ['webgl', 'webgl2']) {
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext(kind);
      if (!gl) { out[kind] = null; continue; }
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      out[kind] = {
        vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
        renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
      };
    }
    return out;
  })()`);
}
