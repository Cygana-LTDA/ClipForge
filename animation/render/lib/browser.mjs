// chrome-headless-shell control through puppeteer-core (pipe transport) and a
// direct CDPSession per page. Not pure (launches the browser): covered by the
// integration test (test/integration/run.mjs), not by unit tests.
import { pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';
import { RenderError, untrustedHead, untrustedTail } from './errors.mjs';
import { VERTICAL } from './format.mjs';
import { WEBGL_INFO_EXPRESSION } from './gpu.mjs';
import { imageSize } from './image.mjs';
import { checkRequestUrl } from './paths.mjs';

export const READY_TIMEOUT_MS = 30_000;
export const SEEK_TIMEOUT_MS = 10_000;
export const CAPTURE_TIMEOUT_MS = 30_000;
// A seek that has not resolved after this long gets noDisplayUpdates frames
// (see seekFrame).
const SEEK_PUMP_GRACE_MS = 50;
const PUMP_INTERVAL_MS = 16;

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

export function withTimeout(promise, ms, onTimeout) {
  let timer;
  return Promise.race([
    promise.finally(() => clearTimeout(timer)),
    new Promise((_, reject) => { timer = setTimeout(() => reject(onTimeout()), ms); }),
  ]);
}

export async function launchBrowser({ executablePath, args, userDataDir }) {
  return puppeteer.launch({
    executablePath,
    headless: 'shell',
    // CDP over a pipe: no debugging port is opened on the machine, and Chrome
    // exits by itself when the pipe closes (renderer crash or kill).
    pipe: true,
    defaultViewport: null,
    args,
    userDataDir,
    protocolTimeout: 120_000,
    // The renderer owns signal handling (lifecycle.mjs) so it can delete the
    // partial files after the browsers are gone.
    handleSIGINT: false,
    handleSIGTERM: false,
    handleSIGHUP: false,
  });
}

// Opens a blank page ready for capture. With beginFrame the target is created
// with enableBeginFrameControl, so nothing is drawn until the renderer issues
// HeadlessExperimental.beginFrame (F0 item 2).
// `transparent` (overlay profile): the default page background becomes fully
// transparent, so a capture keeps alpha wherever the composition paints nothing.
export async function openPage(browser, { beginFrame, deviceScaleFactor, transparent = false, layout = VERTICAL }) {
  let page;
  if (beginFrame) {
    const browserSession = await browser.target().createCDPSession();
    try {
      const { targetId } = await browserSession.send('Target.createTarget', {
        url: 'about:blank', enableBeginFrameControl: true, width: layout.width, height: layout.height,
      });
      const target = await browser.waitForTarget(candidate => candidate._targetId === targetId, { timeout: 30_000 });
      page = await target.page();
    } finally {
      await browserSession.detach().catch(() => {});
    }
  } else {
    page = await browser.newPage();
  }
  const session = await page.createCDPSession();
  // The layout always has the size of the composition in CSS pixels; the draft
  // only changes the device scale factor (720x1280 captures of a 1080x1920 one).
  await session.send('Emulation.setDeviceMetricsOverride', { width: layout.width, height: layout.height, deviceScaleFactor, mobile: false });
  if (transparent) await session.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  return { page, session };
}

// Pumps noDisplayUpdates frames while `promise` is pending. In beginFrame mode
// the page gets no frames unless asked, and loading (fonts, layout, the load
// event, img.decode()) needs main frames; rAF still never fires (§6.6 warm-up).
async function whilePumping(session, promise, { delayMs = 0 } = {}) {
  let pending = true;
  const done = promise.finally(() => { pending = false; });
  const pump = (async () => {
    if (delayMs > 0) await Promise.race([sleep(delayMs), done.catch(() => {})]);
    while (pending) {
      await session.send('HeadlessExperimental.beginFrame', { noDisplayUpdates: true }).catch(() => {});
      if (pending) await sleep(PUMP_INTERVAL_MS);
    }
  })();
  try {
    return await done;
  } finally {
    await pump;
  }
}

export async function evaluate(session, expression) {
  const response = await session.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (response.exceptionDetails) {
    const details = response.exceptionDetails;
    throw new Error(untrustedHead(details.exception?.description ?? details.exception?.value ?? details.text, 600));
  }
  return response.result.value;
}

// Network allow-list and page error tracking for one page.
export async function guardPage(session, allowedRoots) {
  const state = { blocked: [], exceptions: [] };
  session.on('Fetch.requestPaused', event => {
    const url = event.request.url;
    const verdict = checkRequestUrl(url, allowedRoots);
    if (verdict.allowed) {
      session.send('Fetch.continueRequest', { requestId: event.requestId }).catch(() => {});
    } else {
      state.blocked.push({ url: untrustedTail(url, 300), reason: verdict.reason });
      session.send('Fetch.failRequest', { requestId: event.requestId, errorReason: 'BlockedByClient' }).catch(() => {});
    }
  });
  await session.send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  session.on('Runtime.exceptionThrown', event => {
    const details = event.exceptionDetails ?? {};
    state.exceptions.push(untrustedHead(details.exception?.description ?? details.text, 600));
  });
  await session.send('Runtime.enable');
  await session.send('Page.enable');
  return state;
}

// Throws when the page tried a blocked request or threw an uncaught exception.
export function assertPageHealthy(state, where = {}) {
  if (state.blocked.length > 0) {
    const first = state.blocked[0];
    throw new RenderError('render.request_blocked', 'A página pediu um recurso fora da lista permitida (' + first.reason + '): ' + first.url + '. Só file:// dentro de allowedRoots e data: são aceitos.', { ...where, detail: { blocked: state.blocked.slice(0, 10) } });
  }
  if (state.exceptions.length > 0) {
    throw new RenderError('render.runtime_error', 'Exceção não tratada no runtime: ' + state.exceptions[0], { ...where, detail: { exceptions: state.exceptions.slice(0, 5) } });
  }
}

// window.__clipforgeBoot must exist before the bundle runs, so it is
// installed with Page.addScriptToEvaluateOnNewDocument (runtime contract).
export function bootScript(boot) {
  return 'window.__clipforgeBoot = ' + JSON.stringify(boot) + ';';
}

export function buildBoot(input) {
  const assets = {};
  // `frames` (video assets only) is set by withVideoFrames (lib/video-frames.mjs) after validation; the runtime
  // shows those pre-extracted images instead of decoding the video (BootVideoFrames in src/runtime/contract.ts).
  // `data` (lottie assets only) is the parsed animation set by withLottieData (lib/lottie.mjs).
  for (const asset of input.assets) {
    assets[asset.assetId] = {
      kind: asset.kind,
      url: pathToFileURL(asset.path).href,
      ...(asset.frames ? { frames: asset.frames } : {}),
      ...(asset.data ? { data: asset.data } : {}),
    };
  }
  return {
    // Overlay only (absent otherwise, so the other profiles keep the same boot): the runtime clears the
    // page and the root backgrounds instead of painting the brand's bg (docs/index.html#animacao-overlay).
    ...(input.profile === 'overlay' ? { background: 'transparent' } : {}),
    composition: input.composition,
    fonts: input.fonts.map(font => ({
      token: font.token,
      family: font.family,
      url: pathToFileURL(font.path).href,
      weight: font.weight.min + ' ' + font.weight.max,
      style: font.style,
    })),
    assets,
  };
}

// Navigates to the runtime entry and waits for window.__clipforge.ready.
export async function loadRuntime(session, { entry, boot, beginFrame, durationFrames, state, where }) {
  await session.send('Page.addScriptToEvaluateOnNewDocument', { source: bootScript(boot) });
  const loaded = new Promise(resolve => session.once('Page.loadEventFired', resolve));
  const readyExpression = `(async () => {
    const runtime = window.__clipforge;
    if (!runtime) throw new Error('runtime.boot_missing: window.__clipforge ausente depois do load');
    await runtime.ready;
    return { contractVersion: runtime.contractVersion, durationFrames: runtime.durationFrames };
  })()`;
  const steps = (async () => {
    const navigation = await session.send('Page.navigate', { url: pathToFileURL(entry).href });
    if (navigation.errorText) throw new RenderError('render.runtime_error', 'Falha ao abrir o runtime (' + navigation.errorText + '): ' + entry, where);
    await loaded;
    return evaluate(session, readyExpression);
  })();
  let info;
  try {
    info = await withTimeout(beginFrame ? whilePumping(session, steps) : steps, READY_TIMEOUT_MS,
      () => new RenderError('render.runtime_not_ready', 'window.__clipforge.ready não resolveu em ' + READY_TIMEOUT_MS / 1000 + ' s.', where));
  } catch (error) {
    assertPageHealthy(state, where);
    if (error instanceof RenderError) throw error;
    throw new RenderError('render.runtime_error', 'O runtime falhou ao iniciar: ' + error.message, where);
  }
  assertPageHealthy(state, where);
  if (info?.contractVersion !== 1) {
    throw new RenderError('render.runtime_error', 'window.__clipforge.contractVersion é ' + JSON.stringify(info?.contractVersion) + '; este renderer fala o contrato 1.', where);
  }
  if (info.durationFrames !== durationFrames) {
    throw new RenderError('render.runtime_error', 'window.__clipforge.durationFrames (' + info.durationFrames + ') difere de composition.durationFrames (' + durationFrames + ').', where);
  }
}

// seek(frame) must resolve with the frame's DOM ready. The runtime only uses
// promises, but img.decode() of an image first shown in this frame is served
// at the next main frame; in beginFrame mode there is none unless pumped. So a
// seek still pending after a short grace gets noDisplayUpdates frames: they
// run the main frame without drawing, and with paused WAAPI and frame-driven
// React the DOM they leave is the same, so the capture stays deterministic.
export async function seekFrame(session, frame, { beginFrame, where }) {
  const evaluation = evaluate(session, 'window.__clipforge.seek(' + frame + ')');
  const guarded = beginFrame ? whilePumping(session, evaluation, { delayMs: SEEK_PUMP_GRACE_MS }) : evaluation;
  try {
    await withTimeout(guarded, SEEK_TIMEOUT_MS, () => new RenderError('render.seek_timeout', 'seek(' + frame + ') não resolveu em ' + SEEK_TIMEOUT_MS / 1000 + ' s.', where));
  } catch (error) {
    if (error instanceof RenderError) throw error;
    throw new RenderError('render.runtime_error', 'seek(' + frame + ') rejeitou: ' + error.message, where);
  }
}

// One capture. beginFrame draws exactly one frame and screenshots it in the
// same call; screenshotData can be missing while the renderer initializes, so
// a few draws are attempted before failing. `fast` compresses a PNG less, with
// the same pixels: for the lint, which decodes the capture and throws it away.
export async function captureFrame(session, { method, format, quality, width, height, where, fast = false }) {
  const screenshot = { format, ...(fast ? { optimizeForSpeed: true } : {}) };
  if (format === 'jpeg') screenshot.quality = quality;
  const attempt = async () => {
    if (method === 'beginFrame') {
      for (let tries = 0; tries < 3; tries++) {
        const response = await session.send('HeadlessExperimental.beginFrame', { screenshot });
        if (response.screenshotData) return Buffer.from(response.screenshotData, 'base64');
      }
      throw new RenderError('render.capture_failed', 'beginFrame não devolveu imagem em 3 tentativas.', where);
    }
    const response = await session.send('Page.captureScreenshot', { ...screenshot, fromSurface: true, captureBeyondViewport: false });
    return Buffer.from(response.data, 'base64');
  };
  let bytes;
  try {
    bytes = await withTimeout(attempt(), CAPTURE_TIMEOUT_MS, () => new RenderError('render.capture_failed', 'Captura sem resposta em ' + CAPTURE_TIMEOUT_MS / 1000 + ' s.', where));
  } catch (error) {
    if (error instanceof RenderError) throw error;
    throw new RenderError('render.capture_failed', 'Falha na captura: ' + untrustedTail(error.message, 400), where);
  }
  const size = imageSize(bytes);
  if (!size || size.format !== format || size.width !== width || size.height !== height) {
    throw new RenderError('render.frame_size_mismatch', 'Quadro capturado com ' + (size ? size.format + ' ' + size.width + 'x' + size.height : 'formato ilegível') + '; esperado ' + format + ' ' + width + 'x' + height + '.', { ...where, detail: { expected: { format, width, height }, actual: size } });
  }
  return bytes;
}

// Startup checks of one browser, in a throwaway page: WebGL renderer string
// (GPU identity) and whether beginFrame can deliver a screenshot of the right
// size. Returns { webgl, beginFrameOk, beginFrameReason }.
export async function probeBrowser(browser, { beginFrame, deviceScaleFactor, format, quality, width, height, layout }) {
  const { page, session } = await openPage(browser, { beginFrame, deviceScaleFactor, layout });
  try {
    const webgl = await withTimeout(beginFrame ? whilePumping(session, evaluate(session, WEBGL_INFO_EXPRESSION)) : evaluate(session, WEBGL_INFO_EXPRESSION),
      30_000, () => new Error('WebGL sem resposta'));
    if (!beginFrame) return { webgl, beginFrameOk: false, beginFrameReason: 'não sondado' };
    let reason = 'beginFrame não devolveu imagem';
    try {
      for (let index = 0; index < 3; index++) await session.send('HeadlessExperimental.beginFrame', { noDisplayUpdates: true });
      for (let tries = 0; tries < 5; tries++) {
        const screenshot = { format };
        if (format === 'jpeg') screenshot.quality = quality;
        const response = await withTimeout(session.send('HeadlessExperimental.beginFrame', { screenshot }), 10_000, () => new Error('beginFrame sem resposta em 10 s'));
        if (response.screenshotData) {
          const size = imageSize(Buffer.from(response.screenshotData, 'base64'));
          if (size && size.width === width && size.height === height) return { webgl, beginFrameOk: true };
          reason = 'beginFrame devolveu ' + (size ? size.width + 'x' + size.height : 'imagem ilegível') + ', esperado ' + width + 'x' + height;
          break;
        }
        await sleep(PUMP_INTERVAL_MS);
      }
    } catch (error) {
      reason = untrustedTail(error.message, 300);
    }
    return { webgl, beginFrameOk: false, beginFrameReason: reason };
  } finally {
    await page.close().catch(() => {});
  }
}
