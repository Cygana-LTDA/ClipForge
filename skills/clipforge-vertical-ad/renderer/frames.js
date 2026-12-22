// Renders overlay.html into transparent PNG frames: for each frame calls window.render(t) and
// screenshots with omitBackground. Frames are split across worker processes (one headless browser
// each) because a 1080x1920 alpha screenshot takes ~1.5 s; the result is identical to a serial run
// because render(t) is a pure function of t.
//
// usage: node frames.js <overlay.html> <outdir> --fps 30 --frames N [--from A --to B] [--workers 4]
//        node frames.js <overlay.html> <outdir> --fps 30 --list 12,40,95 | --list-file frames.txt
//
// --list / --list-file (used by scripts/preview.py) render only the given frames in ONE browser
// session, without workers: launching a browser costs more than a dozen screenshots, so a preview
// of ~12 frames must not pay it 4 times. Each PNG is byte-for-byte what the full render writes for
// that frame (same name o_NNNN.png, same viewport, same omitBackground screenshot), so a preview
// shows exactly what compose will overlay. The last stdout line is a JSON summary
// ({"mode","frames","sessions","seconds"}) that preview.py and the tests read.
//
// --browser gpu|software (edit.json overlay.browser; default gpu, how every video before the field was drawn):
// "software" paints on the CPU, repeats the same pixels in every session and is several times faster, but
// smooths the edges of the letters another way, so a video never changes mode without its document saying so.
//
// Probe options (all optional; without them the render is exactly the historical one):
//   --rects FILE        after render(t), probe.js measures the visible UI units of every rendered
//                       frame; FILE = clipforge.vertical-ad-rects v1 {fps, frames, rects: {"<n>": units}}
//                       (safe zones in zones.py, rhythm in qc.py)
//   --sigs FILE         per-frame signature of everything that paints (clipforge.vertical-ad-frame-sigs
//                       v1: sha1 per frame + a hash of the overlay's non-script assets)
//   --probe-only        call render(t) and probe, no screenshots (all frames of an 800-frame video
//                       in seconds; review.py uses it when rects.json is missing or stale)
//   --reuse-from DIR --reuse-sigs FILE
//                       a frame whose signature is in FILE (rendered with the same assets) is copied
//                       from DIR/o_NNNN.png instead of screenshotted: hook versions re-render only
//                       the frames that differ from the main render, and build.py --blocks re-renders
//                       only the frames that differ from the previous render of the same version.
//                       FILE must come from the same page code (codeHash) and browser version.
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const { fileURLToPath, pathToFileURL } = require('url');

function arg(name, def) { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def; }
const [html, outdir] = process.argv.slice(2);
const fps = +arg('fps', 30);
const from = +arg('from', 0);
const to = +arg('to', +arg('frames', 0) - 1);
const workers = +arg('workers', 4);
const worker = arg('worker', null);
const list = arg('list', null);
const listFile = arg('list-file', null);
const rectsFile = arg('rects', null);
const sigsFile = arg('sigs', null);
const probeOnly = process.argv.includes('--probe-only');
const reuseFrom = arg('reuse-from', null);
const reuseSigs = arg('reuse-sigs', null);
const dependenciesFile = arg('cache-dependencies', null);
const probing = !!(rectsFile || sigsFile || probeOnly || reuseFrom || dependenciesFile);
const crypto = require('crypto');
// Repeated in determinism.cjs (BASE, CONFIGS.software), which measures both; a test compares them.
const BASE = ['--allow-file-access-from-files', '--force-color-profile=srgb'];
const BROWSERS = {
  gpu: BASE,
  software: [...BASE, '--disable-gpu', '--disable-gpu-compositing', '--disable-lcd-text', '--font-render-hinting=none'],
};
const browserMode = arg('browser', 'gpu');
if (!Object.hasOwn(BROWSERS, browserMode)) { console.error(`--browser must be gpu or software, got ${browserMode}`); process.exit(1); }

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
  const p = c.find(x => x && fs.existsSync(x));
  if (!p) throw new Error('Chrome/Edge not found; set CHROME_PATH');
  return p;
}

// Frame list for --list/--list-file: integers separated by commas, spaces or newlines. Invalid
// entries are an error (never skipped): a preview that silently drops a frame would hide it.
function parseList(text) {
  const items = text.split(/[\s,]+/).filter(Boolean);
  const out = [];
  for (const s of items) {
    if (!/^\d+$/.test(s)) throw new Error(`invalid frame number in list: "${s}"`);
    out.push(+s);
  }
  if (!out.length) throw new Error('empty frame list');
  return [...new Set(out)].sort((a, b) => a - b);
}

// Hash of the overlay files that paint without going through the DOM (CSS, fonts, images):
// frames are only reused between two overlay folders whose assets are identical.
function assetsHash(dir) {
  const h = crypto.createHash('sha1');
  (function walk(d, rel) {
    for (const name of fs.readdirSync(d).sort()) {
      const p = path.join(d, name), r = rel ? rel + '/' + name : name;
      if (fs.statSync(p).isDirectory()) walk(p, r);
      else if (!/\.(js|html?)$/i.test(name)) { h.update(r + '\0'); h.update(fs.readFileSync(p)); }
    }
  })(dir, '');
  return h.digest('hex');
}

// Hash of the page code (overlay.html, engine.js, scenes/*.js...) without the per-version data
// files (data.js: edit.json overlay.data). The signature serializes the DOM and the inline styles render(t) writes, not stylesheets
// inside overlay.html nor what a script paints on a canvas: a hook built in the same run shares the
// code anyway, but a re-render of the same version (build.py --blocks) may follow a Skill update,
// and a frame rendered by the old code must not be copied then.
const DATA_FILES = new Set(['timing.js', 'captions.js', 'hook.js', 'timeline.js', 'data.js']);
function codeHash(dir) {
  const h = crypto.createHash('sha1');
  (function walk(d, rel) {
    for (const name of fs.readdirSync(d).sort()) {
      const p = path.join(d, name), r = rel ? rel + '/' + name : name;
      if (fs.statSync(p).isDirectory()) walk(p, r);
      else if (/\.(js|html?)$/i.test(name) && !(rel === '' && DATA_FILES.has(name))) { h.update(r + '\0'); h.update(fs.readFileSync(p)); }
    }
  })(dir, '');
  return h.digest('hex');
}

function loadReuse(browserVersion) {
  if (!reuseFrom || !reuseSigs || !fs.existsSync(reuseSigs)) return null;
  const doc = JSON.parse(fs.readFileSync(reuseSigs, 'utf8'));
  const dir = path.dirname(path.resolve(html));
  if (doc.assets !== assetsHash(dir) || +doc.fps !== fps) {
    console.error('frame reuse skipped: the overlay assets or fps differ from the reused render');
    return null;
  }
  // signatures written before these fields existed are never trusted
  if (doc.code !== codeHash(dir) || doc.browser !== browserVersion) {
    console.error('frame reuse skipped: the page code or the browser differ from the reused render');
    return null;
  }
  const bySig = new Map();
  for (const [f, s] of Object.entries(doc.sigs || {})) {
    const png = path.join(reuseFrom, `o_${String(f).padStart(4, '0')}.png`);
    if (!bySig.has(s) && fs.existsSync(png)) bySig.set(s, png);
  }
  return bySig;
}

function isLocalOverlayAsset(address, root) {
  try {
    const url = new URL(address);
    if (url.protocol === 'data:') return true;
    if (url.protocol !== 'file:') return false;
    const rel = path.relative(root, fs.realpathSync(fileURLToPath(url)));
    return rel !== '..' && !rel.startsWith('..' + path.sep) && !path.isAbsolute(rel);
  } catch {
    return false;
  }
}

// One browser session renders every frame in `frames` (ascending). Shared by the worker mode
// (a contiguous range) and the list mode, so both produce identical PNGs. Returns the probe
// results {rects, sigs, reused} (empty when not probing).
async function renderFrames(frames) {
  const puppeteer = require('puppeteer-core');
  const browser = await puppeteer.launch({ executablePath: browserPath(), headless: true, args: BROWSERS[browserMode] });
  const page = await browser.newPage();
  // The mode is part of the browser's identity: a frame painted on the GPU is never copied into a software render.
  // gpu adds nothing, so the signatures of earlier renders are still valid.
  const identity = await browser.version() + (browserMode === 'gpu' ? '' : ` ${browserMode}`);
  const res = { rects: {}, sigs: {}, reused: 0, allAssetsTracked: true, browser: identity };
  if (dependenciesFile) {
    const root = fs.realpathSync(path.dirname(path.resolve(html)));
    page.on('request', request => {
      // A workspace receipt fingerprints only the overlay tree, never assets elsewhere.
      if (!isLocalOverlayAsset(request.url(), root)) res.allAssetsTracked = false;
    });
  }
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.resolve(html)).href);
  await page.evaluate(() => document.fonts.ready);
  if (errors.length) { console.error('page errors:', errors); process.exit(2); }
  const hasRender = await page.evaluate(() => typeof window.render === 'function');
  if (!hasRender) { console.error('overlay has no window.render(t)'); process.exit(2); }
  if (!probing) {
    for (const f of frames) {
      await page.evaluate(t => window.render(t), f / fps);
      await page.screenshot({ path: path.join(outdir, `o_${String(f).padStart(4, '0')}.png`), omitBackground: true });
    }
  } else {
    await page.evaluate(fs.readFileSync(path.join(__dirname, 'probe.js'), 'utf8'));
    const reuse = loadReuse(res.browser), withSig = !!(sigsFile || reuse);
    for (const f of frames) {
      const r = await page.evaluate((t, s) => { window.render(t); return window.__cfProbe(s); }, f / fps, withSig);
      res.rects[f] = r.units;
      const sig = withSig ? crypto.createHash('sha1').update(r.sig).digest('hex') : null;
      if (sig) res.sigs[f] = sig;
      if (probeOnly) continue;
      const png = path.join(outdir, `o_${String(f).padStart(4, '0')}.png`);
      if (reuse && reuse.has(sig)) { fs.copyFileSync(reuse.get(sig), png); res.reused++; continue; }
      await page.screenshot({ path: png, omitBackground: true });
    }
  }
  await browser.close();
  if (errors.length) { console.error('page errors:', errors); process.exit(2); }
  return res;
}

// Probe files are written whole (temp + rename) so a reader never sees half a JSON.
function writeJson(file, obj) {
  const tmp = file + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(obj));
  fs.renameSync(tmp, file);
}
function writeProbe(res, count) {
  if (rectsFile) writeJson(rectsFile, { schema: 'clipforge.vertical-ad-rects', version: 1, fps, frames: count, rects: res.rects });
  if (sigsFile) writeJson(sigsFile, { schema: 'clipforge.vertical-ad-frame-sigs', version: 1, fps, frames: count,
    assets: assetsHash(path.dirname(path.resolve(html))), code: codeHash(path.dirname(path.resolve(html))),
    browser: res.browser, sigs: res.sigs });
  if (dependenciesFile) writeJson(dependenciesFile, { allAssetsTracked: res.allAssetsTracked });
}

function range(a, b) { const r = []; for (let f = a; f <= b; f++) r.push(f); return r; }

(async () => {
  fs.mkdirSync(outdir, { recursive: true });
  if (worker !== null) {
    const res = await renderFrames(range(from, to));
    if (probing) writeJson(path.join(outdir, `.probe.w${worker}.json`), res);
    return;
  }
  if (list !== null || listFile !== null || probeOnly) {
    const listed = list !== null || listFile !== null;
    const frames = listed ? parseList(list !== null ? list : fs.readFileSync(listFile, 'utf8')) : range(from, to);
    if (!frames.length) throw new Error('pass --frames N, --from/--to or --list');
    const t0 = Date.now();
    const res = await renderFrames(frames);
    if (probing) writeProbe(res, frames.length);
    const seconds = (Date.now() - t0) / 1000;
    const mode = probeOnly ? 'probe' : 'list';
    console.log(`${probeOnly ? 'probed' : 'rendered'} ${frames.length} ${listed ? 'listed ' : ''}frames in ${seconds.toFixed(1)} s (1 browser session)`);
    console.log(JSON.stringify({ mode, frames: frames.length, sessions: 1, seconds: +seconds.toFixed(2), reused: res.reused }));
    return;
  }
  if (!(to >= from)) throw new Error('pass --frames N, --from/--to or --list');
  const n = to - from + 1, per = Math.ceil(n / workers), t0 = Date.now();
  const jobs = [];
  for (let w = 0; w < workers; w++) {
    const a = from + w * per, b = Math.min(to, a + per - 1);
    if (a > b) break;
    jobs.push(new Promise((res, rej) => {
      const extra = [];
      for (const k of ['browser', 'rects', 'sigs', 'reuse-from', 'reuse-sigs', 'cache-dependencies']) {
        if (arg(k, null) !== null) extra.push('--' + k, arg(k, null));
      }
      const p = spawn(process.execPath, [__filename, html, outdir, '--fps', String(fps), '--from', String(a), '--to', String(b), '--worker', String(w), ...extra], { stdio: 'inherit' });
      p.on('exit', code => code === 0 ? res() : rej(new Error(`worker ${w} exited with ${code}`)));
    }));
  }
  await Promise.all(jobs);
  let reused = 0;
  if (probing) {
    const res = { rects: {}, sigs: {}, allAssetsTracked: true, browser: null };
    for (let w = 0; w < jobs.length; w++) {
      const part = path.join(outdir, `.probe.w${w}.json`);
      const r = JSON.parse(fs.readFileSync(part, 'utf8'));
      Object.assign(res.rects, r.rects); Object.assign(res.sigs, r.sigs); reused += r.reused;
      res.allAssetsTracked &&= r.allAssetsTracked;
      res.browser = res.browser === null || res.browser === r.browser ? r.browser : 'mixed';
      fs.unlinkSync(part);
    }
    writeProbe(res, n);
  }
  console.log(`rendered ${n} frames in ${((Date.now() - t0) / 1000).toFixed(1)} s` + (reused ? ` (${reused} reused)` : ''));
})().catch(e => { console.error(e.message); process.exit(1); });
