// Renders overlay.html into transparent PNG frames: for each frame calls window.render(t) and
// screenshots with omitBackground. Frames are split across worker processes (one headless browser
// each) because a 1080x1920 alpha screenshot takes ~1.5 s; the result is identical to a serial run
// because render(t) is a pure function of t.
//
// usage: node frames.js <overlay.html> <outdir> --fps 30 --frames N [--from A --to B] [--workers 4]
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

function arg(name, def) { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def; }
const [html, outdir] = process.argv.slice(2);
const fps = +arg('fps', 30);
const from = +arg('from', 0);
const to = +arg('to', +arg('frames', 0) - 1);
const workers = +arg('workers', 4);
const worker = arg('worker', null);

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
  const p = c.find(x => x && fs.existsSync(x));
  if (!p) throw new Error('Chrome/Edge not found; set CHROME_PATH');
  return p;
}

async function renderRange(a, b) {
  const puppeteer = require('puppeteer-core');
  const browser = await puppeteer.launch({ executablePath: browserPath(), headless: true, args: ['--allow-file-access-from-files', '--force-color-profile=srgb'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.resolve(html)).href);
  await page.evaluate(() => document.fonts.ready);
  if (errors.length) { console.error('page errors:', errors); process.exit(2); }
  const hasRender = await page.evaluate(() => typeof window.render === 'function');
  if (!hasRender) { console.error('overlay has no window.render(t)'); process.exit(2); }
  for (let f = a; f <= b; f++) {
    await page.evaluate(t => window.render(t), f / fps);
    await page.screenshot({ path: path.join(outdir, `o_${String(f).padStart(4, '0')}.png`), omitBackground: true });
  }
  await browser.close();
  if (errors.length) { console.error('page errors:', errors); process.exit(2); }
}

(async () => {
  fs.mkdirSync(outdir, { recursive: true });
  if (worker !== null) { await renderRange(from, to); return; }
  if (!(to >= from)) throw new Error('pass --frames N or --from/--to');
  const n = to - from + 1, per = Math.ceil(n / workers), t0 = Date.now();
  const jobs = [];
  for (let w = 0; w < workers; w++) {
    const a = from + w * per, b = Math.min(to, a + per - 1);
    if (a > b) break;
    jobs.push(new Promise((res, rej) => {
      const p = spawn(process.execPath, [__filename, html, outdir, '--fps', String(fps), '--from', String(a), '--to', String(b), '--worker', String(w)], { stdio: 'inherit' });
      p.on('exit', code => code === 0 ? res() : rej(new Error(`worker ${w} exited with ${code}`)));
    }));
  }
  await Promise.all(jobs);
  console.log(`rendered ${n} frames in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
})().catch(e => { console.error(e.message); process.exit(1); });
