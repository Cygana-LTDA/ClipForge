// Measures caption groups in the overlay page itself, for the safe-zone fit of captions
// (scripts/safearea.py; captions.fitSafe in edit.json). Added 2026-12-07 after the Pixel skit: the
// key-frame preview saw one TikTok overflow of +9 px and the full review five, up to +86 px.
//
// usage: node capfit.js <overlay.html> --in groups.json --out boxes.json
//   groups.json: {"items": [{"w": [[text, t], ...], "k": [i, ...], "c": "g"|"p", "end": t}, ...]}
//                (the captions.js format, with the REAL word times of the video)
//   boxes.json:  {"boxes": [[x0, y0, x1, y1] | null, ...], "lines": [[x0, x1] | null, ...]} in the same order;
//                probe.js clips a box to the frame and drops the words outside it, so "lines" has the whole
//                settled line, past the frame's sides too (build.cut_caption_lines)
//
// Each item is shown through the page's own engine (window.CAPS + window.render(t)), so the
// font, the pill padding, the word margins, the centring on x 540 and the timeline's own changes
// to #cap are the ones of the render. The box is the union of the "caption" unit measured by
// probe.js (the measure review.py and preview.py use) over the moments the group is on screen:
// each word popping in (its scale overshoots ~3.6% with eBack) and the settled line. Read-only:
// nothing is written to the overlay folder.
'use strict';
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

function arg(name, def) { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def; }

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
  const p = c.find(x => x && fs.existsSync(x));
  if (!p) throw new Error('Chrome/Edge not found; set CHROME_PATH');
  return p;
}

// Moments sampled per group: every word at three points of its 0.16 s pop (0.56 is the eBack
// peak, c1 = 1.9 in engine.js) and the settled line, all inside [first word, end).
const POP = 0.16, POP_POINTS = [0.35, 0.5632, 0.8];
function sampleTimes(item) {
  const t0 = item.w[0][1], end = item.end - 0.001, out = [];
  for (const [, t] of item.w) for (const a of POP_POINTS) out.push(t + POP * a);
  out.push(item.w[item.w.length - 1][1] + 0.25);
  return [...new Set(out.map(t => Math.min(Math.max(t, t0), end)))].filter(t => t >= t0);
}

(async () => {
  const [html] = process.argv.slice(2);
  const input = JSON.parse(fs.readFileSync(arg('in'), 'utf8'));
  const puppeteer = require('puppeteer-core');
  const browser = await puppeteer.launch({ executablePath: browserPath(), headless: true, args: ['--allow-file-access-from-files', '--force-color-profile=srgb'] });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(path.resolve(html)).href);
    await page.evaluate(() => document.fonts.ready);
    if (errors.length) { console.error('page errors:', errors); process.exit(2); }
    await page.evaluate(fs.readFileSync(path.join(__dirname, 'probe.js'), 'utf8'));
    const boxes = [], lines = [];
    for (let j = 0; j < input.items.length; j++) {
      const item = input.items[j];
      // engine.js rebuilds the caption DOM only when the group index changes: alternate the index
      // with a placeholder group that is never on screen (it ends before it starts being shown).
      const caps = j % 2 ? [{ w: [['', -100]], k: [], c: 'p', end: -99 }, item] : [item];
      const got = await page.evaluate((caps, times) => {
        window.CAPS = caps;
        let b = null;
        for (const t of times) {
          window.render(t);
          for (const u of window.__cfProbe(false).units) {
            if (u[1] !== 'caption') continue;
            b = b ? [Math.min(b[0], u[2]), Math.min(b[1], u[3]), Math.max(b[2], u[4]), Math.max(b[3], u[5])] : u.slice(2, 6);
          }
        }
        const words = [...document.querySelectorAll('#capLine .w')].map(w => w.getBoundingClientRect());
        return { box: b, line: words.length ? [Math.min(...words.map(r => r.left)), Math.max(...words.map(r => r.right))] : null };
      }, caps, sampleTimes(item));
      boxes.push(got.box); lines.push(got.line);
    }
    fs.writeFileSync(arg('out'), JSON.stringify({ boxes, lines }));
    console.log(JSON.stringify({ measured: boxes.length }));
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e.stack || String(e)); process.exit(1); });
