// Site tools for react videos (a website shown full screen in the vertical video): the mobile version
// of a site measured, recorded scrolling frame by frame, and described for the overlay. They came
// from the Cygana react «site feito por IA» batch (07/12/2026: tools/mobile_map.cjs,
// tools/mobile_scroll.cjs, site/A/text_rects.cjs, site/A/map_elems.cjs), where every batch kept its
// own copy with fixed paths. Same Chrome/Edge and puppeteer-core as frames.js.
//
// usage (from the repository root; paths may be relative to the current folder):
//   node skills/clipforge-vertical-ad/renderer/site.cjs map <url> [--out map.json] [--text-rects]
//        [--select "<css>"]... [--find "<texto>"]... [--live]
//   node skills/clipforge-vertical-ad/renderer/site.cjs scroll <spec.json> [<spec.json>...] [--force]
//   node skills/clipforge-vertical-ad/renderer/site.cjs hash <spec.json>
//   node skills/clipforge-vertical-ad/renderer/site.cjs wait <file> [--timeout 600]
//
// map: the page measured STILL (references/edit-json-fontes.md «React de site»): prefers-reduced-motion,
//   animations and transitions cut to their end state, the whole page scrolled once (reveals on scroll
//   fire, lazy images load) before measuring. Prints {height, max, header, fixed, heads, targets[, text,
//   textFixed]}: y of the h1-h4/footer, boxes of the --select/--find targets, the height of the
//   position:fixed/sticky header (the overlay must keep below it) and, with --text-rects, every text
//   line and icon box (Scenes.avoid). Page px CSS (viewport 360x640; output = x3). --live measures
//   without stopping the animations (the old mobile_map.cjs behaviour, for comparison).
//
// scroll: a 1080x1920 H.264 video of the site scrolling through key positions, frame by frame, plus
//   <out without .mp4>.scroll.json (clipforge.site-scroll v1): scrollY of every frame, the header,
//   the boxes of the spec's targets and the text boxes, measured in the very state the video shows.
//   The overlay reads it through edit.json overlay.data (Scenes.page / pageAt), so scroll keys are
//   never copied into timeline.js again. Several specs run in sequence; a spec whose video and
//   scroll.json are already there with the same spec hash and the same local files is skipped
//   («inalterada»), so a batch re-renders only what changed. --force re-renders everything.
//   spec.json:
//   { "url": "file:///C:/.../index.html" | "https://...",
//     "out": "C:/.../0247.mp4",          // relative paths: from the spec's folder
//     "duration": 7.7, "fps": 30,        // fps optional (30)
//     "scroll": [ {"t": 0, "y": 0}, {"t": 1.5, "y": "#depoimentos"}, {"t": 4, "text": "Fale conosco"},
//                 {"t": 5, "y": "bottom"} ],   // "keys" is the old name, still accepted
//     "targets": [ {"name": "cta", "selector": ".btn-cta"}, {"name": "preco", "text": "R$ 49"} ],
//     "padBottom": 0, "settle": 800, "waitImages": false, "still": false, "animOffset": 0,
//     "viewport": "mobile", "overwrite": false }
//   Key y: px CSS (scrollY), "top", "bottom" (end of the page) or a CSS selector; {"text": "..."} finds
//   the deepest element with that text. Selector and text keys put the element's top "offset" px
//   (default 70) below the top of the screen. Between two keys the page eases in and out (sine);
//   before the first and after the last it stays put.
//   Writing is atomic: the video goes to <out>.part and is renamed at the end, and the scroll.json
//   (written after the video) is the «ready» marker. `wait <file>` (or plate.py --wait) waits until
//   the file exists with no <file>.part being written.
// hash: prints the spec hash the skip check uses.
//
// Why frame by frame: a real-time screen recording drops frames when the CPU is busy (the RVM matte
// ran at the same time). Each frame scrolls to its exact position, and infinite CSS animations
// (neon, emojis, backgrounds) are paused and set to the frame time: the video is the same on any
// machine. Entrance animations (reveal by IntersectionObserver) fire during a pass over the whole
// page and are finished: in the video the sections are already in place.
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { spawn } = require('child_process');
const { fileURLToPath } = require('url');

const TOOL = 'clipforge-site/1';
const VIEWPORTS = {
  mobile: { width: 360, height: 640, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
    ua: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1' },
};
// Animations end at once (duration 0 keeps the end state of an entrance animation with fill-mode
// forwards, where animation:none would drop back to its hidden start) and transitions are off.
const STILL_CSS = '*,*::before,*::after{animation-duration:0s!important;animation-delay:0s!important;' +
  'animation-iteration-count:1!important;transition:none!important;scroll-behavior:auto!important}';
const TRANSITIONS_OFF = '*,*::before,*::after{transition:none!important}';
const PAD = 3, FLOAT_PAD = 14;       // text box margins (px CSS); elements with an infinite animation float
const SPEC_KEYS = new Set(['url', 'out', 'duration', 'fps', 'scroll', 'keys', 'targets', 'padBottom', 'settle',
  'waitImages', 'still', 'animOffset', 'viewport', 'overwrite']);

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/google-chrome', '/usr/bin/chromium'];
  const p = c.find(x => x && fs.existsSync(x));
  if (!p) throw new Error('Chrome/Edge not found; set CHROME_PATH');
  return p;
}

function sha256(buf) { return crypto.createHash('sha256').update(buf).digest('hex'); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
function fail(msg, code = 1) { const e = new Error(msg); e.exitCode = code; throw e; }

// ------------------------------------------------------------------ spec

function normalizeSpec(raw, specFile) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) fail(`${specFile}: the spec must be a JSON object`);
  const unknown = Object.keys(raw).filter(k => !SPEC_KEYS.has(k));
  if (unknown.length) fail(`${specFile}: unknown field(s) ${unknown.join(', ')}`);
  const s = Object.assign({}, raw);
  if (typeof s.url !== 'string' || !s.url) fail(`${specFile}: url is required`);
  if (typeof s.out !== 'string' || !/\.mp4$/i.test(s.out)) fail(`${specFile}: out must be a .mp4 path`);
  s.out = path.resolve(path.dirname(path.resolve(specFile)), s.out);
  if (!(typeof s.duration === 'number' && s.duration > 0)) fail(`${specFile}: duration must be a number of seconds > 0`);
  s.fps = s.fps === undefined ? 30 : s.fps;
  if (!(Number.isInteger(s.fps) && s.fps > 0 && s.fps <= 60)) fail(`${specFile}: fps must be an integer from 1 to 60`);
  if (s.scroll !== undefined && s.keys !== undefined) fail(`${specFile}: use scroll or keys, not both`);
  const keys = s.scroll !== undefined ? s.scroll : s.keys;
  delete s.keys;
  if (!Array.isArray(keys) || !keys.length) fail(`${specFile}: scroll must be a non-empty list of {t, y}`);
  s.scroll = keys.map((k, i) => {
    const where = `${specFile}: scroll[${i}]`;
    if (!k || typeof k !== 'object') fail(`${where} must be an object {t, y}`);
    const bad = Object.keys(k).filter(x => !['t', 'y', 'text', 'offset'].includes(x));
    if (bad.length) fail(`${where}: unknown field(s) ${bad.join(', ')}`);
    if (!(typeof k.t === 'number' && k.t >= 0)) fail(`${where}.t must be a number of seconds >= 0`);
    if ((k.y === undefined) === (k.text === undefined)) fail(`${where} needs exactly one of y or text`);
    if (k.y !== undefined && !(typeof k.y === 'number' || (typeof k.y === 'string' && k.y.trim()))) fail(`${where}.y must be px, "top", "bottom" or a CSS selector`);
    if (k.text !== undefined && !(typeof k.text === 'string' && k.text.trim())) fail(`${where}.text must be a non-empty string`);
    if (k.offset !== undefined && typeof k.offset !== 'number') fail(`${where}.offset must be px`);
    return Object.assign({}, k);
  }).sort((a, b) => a.t - b.t);
  s.targets = s.targets === undefined ? [] : s.targets;
  if (!Array.isArray(s.targets)) fail(`${specFile}: targets must be a list of {name, selector | text}`);
  const names = new Set();
  for (const [i, tg] of s.targets.entries()) {
    if (!tg || typeof tg.name !== 'string' || !tg.name) fail(`${specFile}: targets[${i}] needs a name`);
    if ((tg.selector === undefined) === (tg.text === undefined)) fail(`${specFile}: targets[${i}] needs exactly one of selector or text`);
    if (names.has(tg.name)) fail(`${specFile}: repeated target name ${tg.name}`);
    names.add(tg.name);
  }
  s.viewport = s.viewport === undefined ? 'mobile' : s.viewport;
  if (!VIEWPORTS[s.viewport]) fail(`${specFile}: viewport must be one of ${Object.keys(VIEWPORTS).join(', ')}`);
  s.padBottom = s.padBottom || 0;
  s.settle = s.settle == null ? 800 : s.settle;
  s.waitImages = !!s.waitImages;
  s.still = !!s.still;
  s.animOffset = s.animOffset || 0;
  return s;
}

// What decides the pixels (not out/overwrite): same hash + same local files = same video.
function specHash(s) {
  const keep = { tool: TOOL, url: s.url, duration: s.duration, fps: s.fps, scroll: s.scroll, targets: s.targets,
    padBottom: s.padBottom, settle: s.settle, waitImages: s.waitImages, still: s.still, animOffset: s.animOffset,
    viewport: s.viewport };
  return sha256(JSON.stringify(keep));
}

function scrollJsonPath(out) { return out.replace(/\.mp4$/i, '') + '.scroll.json'; }

// Local files the page loaded (file:// requests), with their content hash: a changed mock or
// stylesheet re-renders the video even with the same spec. Remote resources cannot be checked here.
function filesUnchanged(files) {
  for (const [p, h] of Object.entries(files || {})) {
    try { if (sha256(fs.readFileSync(p)) !== h) return false; } catch { return false; }
  }
  return true;
}

function upToDate(s, hash) {
  const sj = scrollJsonPath(s.out);
  if (!fs.existsSync(s.out) || !fs.existsSync(sj) || fs.existsSync(s.out + '.part')) return false;
  try {
    const doc = JSON.parse(fs.readFileSync(sj, 'utf8'));
    return doc.specHash === hash && doc.frames === Math.round(s.duration * s.fps) && filesUnchanged(doc.files) &&
      doc.video && doc.video.bytes === fs.statSync(s.out).size;
  } catch { return false; }
}

// ------------------------------------------------------------------ page

async function openPage(url, viewport, { still = false } = {}) {
  const puppeteer = require('puppeteer-core');
  const vp = VIEWPORTS[viewport];
  const browser = await puppeteer.launch({ executablePath: browserPath(), headless: true,
    args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--hide-scrollbars'] });
  const page = await browser.newPage();
  const files = {};
  page.on('requestfinished', req => {
    try {
      const u = new URL(req.url());
      if (u.protocol === 'file:') { const p = fileURLToPath(u); if (fs.existsSync(p)) files[p] = sha256(fs.readFileSync(p)); }
    } catch { /* not a local file */ }
  });
  await page.setUserAgent(vp.ua);
  await page.setViewport({ width: vp.width, height: vp.height, deviceScaleFactor: vp.deviceScaleFactor, isMobile: vp.isMobile, hasTouch: vp.hasTouch });
  if (still) await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  await page.goto(url, { waitUntil: 'networkidle2', timeout: 90000 });
  if (still) await page.addStyleTag({ content: STILL_CSS });
  return { browser, page, files, vp };
}

// One pass over the whole page (reveals on scroll fire, lazy images start), optional room below the
// footer, image wait and settle. Returns the max scrollY.
async function prime(page, { padBottom = 0, settle = 800, waitImages = false } = {}) {
  return page.evaluate(async (padBottom, settle, waitImages) => {
    document.documentElement.style.scrollBehavior = 'auto';
    document.body.style.scrollBehavior = 'auto';
    if (waitImages) document.querySelectorAll('img[loading="lazy"]').forEach(i => { i.loading = 'eager'; });
    if (padBottom > 0) {
      const last = document.querySelector('footer') || document.body;
      let bg = getComputedStyle(last).backgroundColor;
      if (!bg || bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent') bg = getComputedStyle(document.body).backgroundColor;
      if (!bg || bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent') bg = '#000';
      const pad = document.createElement('div');
      pad.style.cssText = `height:${padBottom}px;background:${bg};width:100%`;
      pad.dataset.cfPad = '1';
      document.body.appendChild(pad);
    }
    const h = document.documentElement.scrollHeight;
    for (let y = 0; y < h; y += 300) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); }
    window.scrollTo(0, document.documentElement.scrollHeight);
    await new Promise(r => setTimeout(r, 60));
    if (waitImages) {
      const t0 = Date.now();
      while (Date.now() - t0 < 20000 && [...document.images].some(i => !i.complete)) await new Promise(r => setTimeout(r, 200));
    }
    window.scrollTo(0, 0);
    await new Promise(r => setTimeout(r, settle));
    return Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
  }, padBottom, settle, waitImages);
}

// The animation state of the frame at `ms`: entrance animations finished, infinite ones paused at ms.
async function stepAnimations(page, y, ms) {
  await page.evaluate((y, ms) => {
    if (y !== null) window.scrollTo(0, y);
    for (const a of document.getAnimations()) {
      const it = a.effect && a.effect.getTiming ? a.effect.getTiming().iterations : 1;
      if (it === Infinity) { a.pause(); a.currentTime = ms; }
      else if (a.playState !== 'finished') { try { a.finish(); } catch (e) { /* no defined end */ } }
    }
  }, y, ms);
}

// Everything the overlay needs to know about the page, in page px CSS at scrollY 0. Elements pinned
// to the screen (position fixed, or a sticky header stuck at the top) are in screen px instead and
// listed apart: they do not scroll.
async function measure(page, targets, withText) {
  return page.evaluate(async (targets, withText, PAD, FLOAT_PAD) => {
    const frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const vw = innerWidth, vh = innerHeight;
    const height = document.documentElement.scrollHeight, max = Math.max(0, height - vh);
    const opacityCache = new Map();
    const opacity = el => {
      if (!el || el === document.documentElement) return 1;
      if (opacityCache.has(el)) return opacityCache.get(el);
      const cs = getComputedStyle(el);
      const o = (cs.display === 'none' ? 0 : parseFloat(cs.opacity)) * opacity(el.parentElement);
      opacityCache.set(el, o);
      return o;
    };
    const visible = el => { const cs = getComputedStyle(el); return cs.visibility !== 'hidden' && opacity(el) > 0.05; };
    // laid out, even if transparent right now (a section revealed only while on screen still has its place)
    const placed = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
    const label = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.classList[0] ? '.' + el.classList[0] : '');
    const r4 = b => [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)];

    // pinned elements: measured with the page scrolled one screen down, where a sticky header is stuck
    const probeY = Math.min(max, vh);
    window.scrollTo(0, probeY); await frame();
    const pinned = new Set(), fixed = [];
    for (const el of document.querySelectorAll('body *')) {
      const pos = getComputedStyle(el).position;
      if (pos !== 'fixed' && pos !== 'sticky') continue;
      const b = el.getBoundingClientRect();
      if (b.width < 1 || b.height < 1 || !visible(el)) continue;
      const stuck = pos === 'fixed' || (b.top <= 1 && b.bottom > 0 && b.width >= 0.6 * vw);
      if (!stuck) continue;
      pinned.add(el);
      fixed.push({ el: label(el), position: pos, box: r4(b) });
    }
    const isPinned = el => { for (let e = el; e && e !== document.body; e = e.parentElement) if (pinned.has(e)) return true; return false; };
    const wide = f => f.box[2] >= 0.6 * vw && f.box[3] < vh / 2;
    const tops = fixed.filter(f => wide(f) && f.box[1] <= 1);
    const bottoms = fixed.filter(f => wide(f) && f.box[1] + f.box[3] >= vh - 1);
    const header = { height: tops.length ? Math.max(...tops.map(f => f.box[1] + f.box[3])) : 0,
      bottom: bottoms.length ? vh - Math.min(...bottoms.map(f => f.box[1])) : 0 };
    // pinned text and boxes are read here, in screen px
    const textFixed = [];
    window.scrollTo(0, 0); await frame();

    const floating = new Set();
    for (const a of document.getAnimations()) {
      try { if (a.effect.getTiming().iterations === Infinity && a.effect.target) floating.add(a.effect.target); } catch (e) { /* no target */ }
    }
    const isFloat = el => { for (let e = el; e && e !== document.body; e = e.parentElement) if (floating.has(e)) return true; return false; };
    const pageBox = (b, el) => (isPinned(el) ? [b.left, b.top, b.width, b.height] : [b.left, b.top + scrollY, b.width, b.height]);

    // Box of an element as it shows on screen: scrolled into view first, because a block revealed
    // on scroll sits off its place (translateY) while it is off screen.
    const onScreen = async el => {
      if (isPinned(el)) return el.getBoundingClientRect();
      const top = el.getBoundingClientRect().top + scrollY;
      window.scrollTo(0, Math.max(0, Math.min(max, top - vh / 3)));
      await frame(); await new Promise(r => setTimeout(r, 30));
      return el.getBoundingClientRect();
    };
    const heads = [];
    for (const e of document.querySelectorAll('h1,h2,h3,h4,footer')) {
      if (!placed(e)) continue;
      const b = await onScreen(e);
      heads.push({ tag: e.tagName.toLowerCase(), y: Math.round(b.top + scrollY),
        text: (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60) });
    }

    const byText = txt => {
      const want = txt.replace(/\s+/g, ' ').trim().toLowerCase();
      const has = e => (e.innerText || '').replace(/\s+/g, ' ').toLowerCase().includes(want);
      const all = [...document.querySelectorAll('body *')]
        .filter(e => !['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName) && placed(e) && has(e));
      return all.filter(e => ![...e.children].some(has))[0] || all[all.length - 1] || null;
    };
    const found = {};
    for (const tg of targets) {
      let el = null, count = 0;
      if (tg.selector !== undefined) {
        let list = [];
        try { list = [...document.querySelectorAll(tg.selector)]; } catch (e) { found[tg.name] = { error: 'invalid selector' }; continue; }
        list = list.filter(placed);
        count = list.length; el = list[0] || null;
      } else { el = byText(tg.text); count = el ? 1 : 0; }
      if (!el) { found[tg.name] = null; continue; }
      const b = await onScreen(el);
      found[tg.name] = { box: pageBox(b, el).map(Math.round), pinned: isPinned(el), count, el: label(el) };
    }
    window.scrollTo(0, 0); await frame();

    const out = { height, max, header, fixed, heads, targets: found };
    if (withText) {
      // Read screen by screen, as the video shows the page: a section that hides again once it
      // leaves the screen (reveal on scroll both ways) is measured where it is visible.
      const text = [], seen = new Set();
      const push = (b, el, pin) => {
        if (b.width < 2 || b.height < 2) return;
        if (b.right < 0 || b.left > vw) return;            // off-canvas menus
        if (!pin && (b.bottom < 0 || b.top > vh)) return;  // read on the screen where it shows
        const pad = isFloat(el) ? FLOAT_PAD : PAD;
        const [x, y, w, h] = pageBox(b, el);
        const r = [Math.round(x - pad), Math.round(y - pad), Math.round(w + 2 * pad), Math.round(h + 2 * pad)];
        const key = (pin ? 'f' : 'p') + r.join(',');
        if (seen.has(key)) return;
        seen.add(key);
        (pin ? textFixed : text).push(r);
      };
      const collect = withPinned => {
        opacityCache.clear();
        const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        for (let n = tw.nextNode(); n; n = tw.nextNode()) {
          if (!n.textContent.trim()) continue;
          const el = n.parentElement;
          if (!el || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(el.tagName)) continue;
          const pin = isPinned(el);
          if ((pin && !withPinned) || !visible(el)) continue;
          const rg = document.createRange(); rg.selectNodeContents(n);
          for (const b of rg.getClientRects()) push(b, el, pin);
        }
        document.querySelectorAll('img,svg,video,canvas,button,input,select,textarea,[role="button"],[role="img"]').forEach(el => {
          if (el.closest('svg') && el.closest('svg') !== el) return;
          const pin = isPinned(el);
          if ((pin && !withPinned) || !visible(el)) return;
          push(el.getBoundingClientRect(), el, pin);
        });
      };
      const step = Math.max(1, Math.round(vh / 2));
      for (let y = 0; ; y += step) {
        window.scrollTo(0, Math.min(y, max)); await frame(); await new Promise(r => setTimeout(r, 30));
        collect(y === 0);
        if (y >= max) break;
      }
      window.scrollTo(0, 0); await frame();
      out.text = text;
      out.textFixed = textFixed;
    }
    return out;
  }, targets, withText, PAD, FLOAT_PAD);
}

// scroll keys with selector/text resolved to px (clamped to the page)
async function resolveKeys(page, keys, bottom) {
  const out = [];
  for (const k of keys) {
    let y = k.y;
    if (k.text !== undefined || (typeof y === 'string' && y !== 'top' && y !== 'bottom')) {
      const off = k.offset === undefined ? 70 : k.offset;
      const top = await page.evaluate(async (sel, txt) => {
        let el = null;
        if (sel !== null) { try { el = document.querySelector(sel); } catch (e) { return 'invalid'; } }
        else {
          const want = txt.replace(/\s+/g, ' ').trim().toLowerCase();
          const has = e => (e.innerText || '').replace(/\s+/g, ' ').toLowerCase().includes(want);
          const all = [...document.querySelectorAll('body *')].filter(e => !['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName) && e.getClientRects().length && has(e));
          el = all.filter(e => ![...e.children].some(has))[0] || all[all.length - 1] || null;
        }
        if (!el) return null;
        // measured on screen: a block revealed on scroll is off its place while off screen
        window.scrollTo(0, Math.max(0, el.getBoundingClientRect().top + scrollY - innerHeight / 3));
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        await new Promise(r => setTimeout(r, 30));
        const top = el.getBoundingClientRect().top + scrollY;
        window.scrollTo(0, 0);
        return top;
      }, k.text === undefined ? y : null, k.text === undefined ? null : k.text);
      const what = k.text !== undefined ? `text "${k.text}"` : `selector "${y}"`;
      if (top === 'invalid') fail(`scroll key at t=${k.t}: invalid ${what}`);
      if (top === null) fail(`scroll key at t=${k.t}: ${what} not found on the page`);
      y = Math.round(top - off);
    } else if (y === 'top') y = 0;
    else if (y === 'bottom') y = bottom;
    out.push({ t: k.t, y: Math.max(0, Math.min(bottom, y)) });
  }
  return out;
}

const ease = p => -(Math.cos(Math.PI * p) - 1) / 2;
function yAt(keys, t) {
  if (t <= keys[0].t) return keys[0].y;
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i], b = keys[i + 1];
    if (t <= b.t) return a.y + (b.y - a.y) * ease((t - a.t) / Math.max(1e-6, b.t - a.t));
  }
  return keys[keys.length - 1].y;
}

// ------------------------------------------------------------------ atomic files

function writeJsonAtomic(file, obj) {
  const tmp = file + '.part';
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 1) + '\n');
  fs.renameSync(tmp, file);
}

// A <file>.part another process is still writing (modified in the last 2 minutes) blocks; an older
// one is the leftover of a killed run and is removed.
function claimPart(part) {
  if (fs.existsSync(part)) {
    const age = (Date.now() - fs.statSync(part).mtimeMs) / 1000;
    if (age < 120) fail(`${part} is being written by another process (delete it if nothing is running)`, 2);
    fs.unlinkSync(part);
  }
}

async function waitReady(file, timeoutS) {
  const t0 = Date.now();
  let said = false;
  while (!(fs.existsSync(file) && !fs.existsSync(file + '.part'))) {
    if ((Date.now() - t0) / 1000 > timeoutS) fail(`timeout: ${file} not ready after ${timeoutS} s`, 3);
    if (!said) { console.log(`aguardando ${file}...`); said = true; }
    await sleep(1000);
  }
}

// ------------------------------------------------------------------ commands

async function cmdMap(args) {
  const url = args._[0];
  if (!url) fail('usage: site.cjs map <url> [--out FILE] [--text-rects] [--select CSS]... [--find TEXT]... [--live]');
  const live = args.flags.has('live');
  const targets = [...args.multi.select.map(s => ({ name: s, selector: s })), ...args.multi.find.map(s => ({ name: s, text: s }))];
  const { browser, page, vp } = await openPage(url, 'mobile', { still: !live });
  try {
    const bottom = await prime(page, { settle: live ? 0 : 800 });
    if (!live) await stepAnimations(page, 0, 0);
    const m = await measure(page, targets, args.flags.has('text-rects'));
    const doc = Object.assign({ url, viewport: { name: 'mobile', width: vp.width, height: vp.height, scale: vp.deviceScaleFactor },
      still: !live, bottom }, m);
    const missing = Object.entries(m.targets).filter(([, v]) => !v || v.error).map(([k]) => k);
    if (missing.length) console.error(`not found: ${missing.join(' | ')}`);
    if (m.header.height) console.error(`cabeçalho fixo: ${m.header.height} px CSS (${m.header.height * vp.deviceScaleFactor} px na saída)`);
    const text = JSON.stringify(doc, null, 1);
    if (args.opts.out) writeJsonAtomic(path.resolve(args.opts.out), doc);
    else console.log(text);
  } finally { await browser.close(); }
}

async function renderScroll(s, hash) {
  const n = Math.round(s.duration * s.fps);
  const sj = scrollJsonPath(s.out), part = s.out + '.part';
  claimPart(part);
  fs.mkdirSync(path.dirname(s.out), { recursive: true });
  fs.writeFileSync(part, '');          // claimed: `wait` and other writers see the write in progress
  // the old marker goes first: a reader waiting on it never pairs it with the new video
  if (fs.existsSync(sj)) fs.unlinkSync(sj);
  let browser = null, enc = null;
  try {
    const opened = await openPage(s.url, s.viewport, { still: s.still });
    browser = opened.browser;
    const { page, files, vp } = opened;
    const bottom = await prime(page, s);
    // keys and boxes are measured in the state of frame 0 (entrance animations finished, infinite
    // ones at their start), with transitions forced to their end: what the video shows, not the
    // page halfway through a reveal (LE METHOD, 07/12: positions ~28 px off)
    await stepAnimations(page, 0, s.animOffset * 1000);
    const off = s.still ? null : await page.addStyleTag({ content: TRANSITIONS_OFF });
    const keys = await resolveKeys(page, s.scroll, bottom);
    const m = await measure(page, s.targets, true);
    if (off) await page.evaluate(el => el.remove(), off);
    const missing = Object.entries(m.targets).filter(([, v]) => !v || v.error).map(([k]) => k);
    if (missing.length) fail(`${s.out}: target(s) not found on the page: ${missing.join(', ')}`);

    enc = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(s.fps), '-c:v', 'mjpeg',
      '-i', '-', '-vf', 'scale=1080:1920:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium',
      '-crf', '14', '-r', String(s.fps), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      '-f', 'mp4', part], { stdio: ['pipe', 'inherit', 'inherit'] });
    enc.stdin.on('error', () => { /* ffmpeg died: its exit code is reported below */ });
    const closed = new Promise(r => enc.on('close', r));
    const ys = [];
    for (let i = 0; i < n; i++) {
      const t = i / s.fps;
      const y = Math.round(yAt(keys, t));
      await stepAnimations(page, y, (t + s.animOffset) * 1000);
      const actual = await page.evaluate(() => Math.round(window.scrollY));
      ys.push(actual);
      const buf = await page.screenshot({ type: 'jpeg', quality: 93 });
      if (!enc.stdin.write(buf)) await new Promise(r => enc.stdin.once('drain', r));
      if (i % 60 === 0) console.log(`PROGRESS ${i}/${n} y=${actual}`);
    }
    enc.stdin.end();
    const code = await closed;
    enc = null;
    if (code !== 0) fail(`ffmpeg exited with ${code} for ${s.out}`);
    fs.renameSync(part, s.out);
    writeJsonAtomic(sj, {
      schema: 'clipforge.site-scroll', version: 1, tool: TOOL, specHash: hash, url: s.url, viewport:
        { name: s.viewport, width: vp.width, height: vp.height, scale: vp.deviceScaleFactor },
      fps: s.fps, frames: n, duration: s.duration, still: s.still, bottom, height: m.height, keys,
      scroll: ys, header: m.header, fixed: m.fixed, heads: m.heads, targets: m.targets,
      pad: PAD, floatPad: FLOAT_PAD, text: m.text, textFixed: m.textFixed,
      files, video: { file: path.basename(s.out), bytes: fs.statSync(s.out).size },
    });
    console.log(`ok: ${n} quadros -> ${s.out} (fim da página: y=${bottom}; ${path.basename(sj)})`);
  } finally {
    if (enc) { try { enc.stdin.destroy(); enc.kill(); } catch (e) { /* already gone */ } }
    if (browser) await browser.close();
    if (fs.existsSync(part)) { try { fs.unlinkSync(part); } catch (e) { /* locked */ } }
  }
}

async function cmdScroll(args) {
  if (!args._.length) fail('usage: site.cjs scroll <spec.json> [<spec.json>...] [--force]');
  const force = args.flags.has('force');
  const specs = args._.map(f => {
    let raw;
    try { raw = JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { fail(`${f}: ${e.message}`); }
    return normalizeSpec(raw, f);
  });
  const outs = new Set();
  for (const s of specs) { if (outs.has(s.out)) fail(`two specs write ${s.out}`); outs.add(s.out); }
  let made = 0, kept = 0;
  for (const s of specs) {
    const hash = specHash(s);
    if (!force && upToDate(s, hash)) { console.log(`inalterada: ${s.out}`); kept++; continue; }
    if (fs.existsSync(s.out) && !s.overwrite && !force) fail(`já existe: ${s.out} (spec ou página mudou; use "overwrite": true)`, 2);
    const t0 = Date.now();
    await renderScroll(s, hash);
    console.log(`tempo: ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    made++;
  }
  console.log(`rolagens: ${made} gravada(s), ${kept} inalterada(s)`);
}

function parseArgs(argv) {
  const a = { _: [], flags: new Set(), opts: {}, multi: { select: [], find: [] } };
  for (let i = 0; i < argv.length; i++) {
    const x = argv[i];
    if (x === '--select' || x === '--find') a.multi[x.slice(2)].push(argv[++i]);
    else if (x === '--out' || x === '--timeout') a.opts[x.slice(2)] = argv[++i];
    else if (x.startsWith('--')) a.flags.add(x.slice(2));
    else a._.push(x);
  }
  return a;
}

async function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  const args = parseArgs(rest);
  if (cmd === 'map') return cmdMap(args);
  if (cmd === 'scroll') return cmdScroll(args);
  if (cmd === 'hash') {
    const f = args._[0];
    console.log(specHash(normalizeSpec(JSON.parse(fs.readFileSync(f, 'utf8')), f)));
    return;
  }
  if (cmd === 'wait') {
    if (!args._[0]) fail('usage: site.cjs wait <file> [--timeout S]');
    return waitReady(path.resolve(args._[0]), +(args.opts.timeout || 600));
  }
  fail('usage: site.cjs map|scroll|hash|wait ... (see the header of renderer/site.cjs)');
}

if (require.main === module) {
  main().catch(e => { console.error(e.message || e); process.exit(e.exitCode || 1); });
}
module.exports = { normalizeSpec, specHash, yAt, scrollJsonPath, STILL_CSS, TOOL };
