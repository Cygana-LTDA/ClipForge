// Captures the same overlay frames twice under several browser configurations, so that
// scripts/frame_determinism.py can measure how far two renders of one page differ. Measurement
// only: frames.js, the renderer of the deliveries, does not read anything from here. Its launch
// options are repeated in CONFIGS.current (gpu) and CONFIGS.software and must follow it.
//
// usage: node determinism.cjs <overlay.html> <outdir> --list 12,40,95 [--fps 30]
//        [--configs current,software,shell] [--shell <chrome-headless-shell.exe>]
// Writes <outdir>/<config>/<a|b>/o_NNNN.png; the last stdout line is a JSON summary.
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const puppeteer = require('puppeteer-core');

const [html, outdir] = process.argv.slice(2);
function arg(name, def) { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def; }
const fps = +arg('fps', 30);
const frames = arg('list', '').split(',').filter(Boolean).map(Number);
if (!html || !outdir || !frames.length || frames.some(f => !Number.isInteger(f) || f < 0)) throw new Error('usage: see the header');

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
  const p = c.find(x => x && fs.existsSync(x));
  if (!p) throw new Error('Chrome/Edge not found; set CHROME_PATH');
  return p;
}

const BASE = ['--allow-file-access-from-files', '--force-color-profile=srgb'];
const CONFIGS = {
  // exactly what frames.js launches without --browser
  current: { args: BASE },
  // CPU raster and no subpixel text: nothing left to the GPU driver
  software: { args: [...BASE, '--disable-gpu', '--disable-gpu-compositing', '--disable-lcd-text', '--font-render-hinting=none'] },
  // one compositor frame per request, as the animation engine captures (animation/render/lib/flags.mjs);
  // --deterministic-mode also freezes the page clock, which render(t) never reads
  shell: { shell: true, args: [...BASE, '--deterministic-mode', '--enable-begin-frame-control', '--run-all-compositor-stages-before-draw',
    '--disable-gpu', '--disable-gpu-compositing', '--disable-lcd-text', '--font-render-hinting=none',
    '--disable-threaded-animation', '--disable-threaded-scrolling', '--disable-checker-imaging'] },
};
const names = arg('configs', 'current,software,shell').split(',').filter(Boolean);
for (const n of names) if (!CONFIGS[n]) throw new Error(`unknown config ${n}; use ${Object.keys(CONFIGS).join(', ')}`);

async function openPage(browser, shell) {
  if (!shell) return browser.newPage();
  const session = await browser.target().createCDPSession();
  const { targetId } = await session.send('Target.createTarget', { url: 'about:blank', enableBeginFrameControl: true, width: 1080, height: 1920 });
  return (await browser.waitForTarget(t => t._targetId === targetId)).page();
}

// With BeginFrame control the page gets no frame unless asked: loading and layout need them.
async function pumping(cdp, promise) {
  let pending = true;
  const done = promise.finally(() => { pending = false; });
  while (pending) {
    await cdp.send('HeadlessExperimental.beginFrame', { noDisplayUpdates: true }).catch(() => {});
    await Promise.race([done.catch(() => {}), new Promise(r => setTimeout(r, 16))]);
  }
  return done;
}

async function capture(name, list, dir) {
  const cfg = CONFIGS[name];
  const browser = await puppeteer.launch({ executablePath: cfg.shell ? arg('shell') : browserPath(), headless: cfg.shell ? 'shell' : true, args: cfg.args });
  try {
    const page = await openPage(browser, cfg.shell), version = await browser.version();
    const cdp = await page.createCDPSession();
    const wait = p => cfg.shell ? pumping(cdp, p) : p;
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
    await wait(page.goto(pathToFileURL(path.resolve(html)).href));
    await wait(page.evaluate(() => document.fonts.ready.then(() => true)));
    if (cfg.shell) await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
    const t0 = Date.now();
    for (const f of list) {
      const file = path.join(dir, `o_${String(f).padStart(4, '0')}.png`);
      await wait(page.evaluate(t => window.render(t), f / fps));
      if (!cfg.shell) { await page.screenshot({ path: file, omitBackground: true }); continue; }
      let shot = null;
      for (let i = 0; i < 3 && !shot; i++) shot = (await cdp.send('HeadlessExperimental.beginFrame', { screenshot: { format: 'png' } })).screenshotData;
      if (!shot) throw new Error(`${name}: beginFrame returned no image for frame ${f}`);
      fs.writeFileSync(file, Buffer.from(shot, 'base64'));
    }
    if (errors.length) throw new Error('page errors: ' + errors.join('; '));
    return { version, seconds: (Date.now() - t0) / 1000 };
  } finally {
    await browser.close();
  }
}

(async () => {
  const summary = {};
  for (const name of names) {
    if (CONFIGS[name].shell && !arg('shell')) { summary[name] = { skipped: 'no --shell' }; continue; }
    const half = Math.ceil(frames.length / 2);
    const runs = { a: [frames], b: [frames.slice(0, half), frames.slice(half)] };   // b: two sessions, as frames.js workers split a video
    let seconds = 0, version = null;
    for (const [run, lists] of Object.entries(runs)) {
      const dir = path.join(outdir, name, run);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
      for (const list of lists.filter(l => l.length)) { const r = await capture(name, list, dir); seconds += r.seconds; version = r.version; }
    }
    summary[name] = { browser: version, secondsPerFrame: +(seconds / (2 * frames.length)).toFixed(3) };
  }
  console.log(JSON.stringify(summary));
})().catch(e => { console.error(e.message); process.exit(1); });
