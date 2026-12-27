// Cover (thumbnail) of a vertical video, from a capa.json next to the video's work folder.
// Usage (from the repository root):  node verticalad/covers/cover.js <capa.json> [--guias]
//
// Before 07/12/2026 this generator was copied from video folder to video folder (Lote 30-11 ->
// Lote 03-12 -> pixel-backup-v3 -> pixel-cta-fornecedor), each copy with its own fixes. This is the
// approved state of 04/12 (Pixel «Não paga esse boleto!»), made generic:
// - photo: `image` (a frame picked with scripts/cover_frames.py, already tonemapped from HDR) or
//   `base` + `at` (a frame of the treated base.mp4); `face` [x, y] in the image's pixels, `zoom`
//   (default 1.5 for a 1080-wide image) or `offset` [x, y] for a free position;
// - neutral dark gradients, no red glow (03/12: "nada de laranja", only kit colours), pill shadow black;
// - kit colours by default: pill = accentDeep, kicker = accentHi, kicker dashes = accent;
// - title of up to 5 words in 1-2 lines (`*word*` = pill), shrunk to fit 800 px; kicker above it;
// - everything inside the 3:4 grid crop (y 240-1680) and out of the Reels bands (top 220, bottom
//   from 1500, buttons x 940+ y 1000-1500); --guias draws them.
// Cygana react of 07/12 (frente A item 8, frente B item 8), all optional:
// - `image` may be an iPhone HEIC (decoded to PNG first: Chrome does not show HEIC);
// - `cutout: true` (or {ratio, levels: [lo, hi]}) cuts the person out with scripts/recorte/matte.py --still;
// - `background`: an image or a video (frame at `bgAt` s) drawn 1080 wide under the photo, moved by
//   `bgOffset` [x, y] (the site behind the cut-out person);
// - `faceFree: true` puts the face on `faceTarget` even past the photo's edge; the uncovered part shows
//   the background or the dark #0A0A0A, and the photo fades out at that edge;
// - `textTop: "auto"` moves the title off the face (above it, else below); without it the title stays
//   at `textTop` (1110) and a face under the title is only reported.
// The look (title, pill text, background colour, gradients, text area) is a choice of capa.json: look.js.
// Outputs (`out`, relative to capa.json; optional `outAbs`) are never overwritten.
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const { pathToFileURL } = require('url');

const MODULE = path.resolve(__dirname, '..');
const ROOT = path.resolve(MODULE, '..');
const BRANDS = path.join(ROOT, 'skills', 'clipforge-vertical-ad', 'brands');   // the same as module_home.BRANDS_DIR
const puppeteer = require(path.join(MODULE, 'renderer/node_modules/puppeteer-core'));
const { look } = require('./look.js');

const args = process.argv.slice(2);
const guias = args.includes('--guias');
const cfgPath = args.find(a => !a.startsWith('--'));
if (!cfgPath) { console.error('uso: node cover.js <capa.json> [--guias]'); process.exit(2); }
const HERE = path.dirname(path.resolve(cfgPath));
const WORK = path.join(HERE, 'work');
fs.mkdirSync(WORK, { recursive: true });
const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
const covers = cfg.covers || [cfg];

function browserPath() {
  const c = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'];
  return c.find(x => x && fs.existsSync(x));
}

const rel = p => path.isAbsolute(p) ? p : path.join(HERE, p);
const NO_BROWSER = /\.(heic|heif|tif|tiff)$/i;          // formats Chrome cannot draw
const VIDEO = /\.(mp4|mov|m4v|mkv|webm)$/i;

function ffmpegFrame(src, out, at) {
  // no -vf: an iPhone HEIC is a tile grid that FFmpeg 9.1 assembles itself and refuses to filter
  const r = spawnSync('ffmpeg', ['-v', 'error', '-y', ...(at != null ? ['-ss', String(at)] : []), '-i', src,
    '-frames:v', '1', '-update', '1', out]);
  if (r.status !== 0 || !fs.existsSync(out)) throw new Error(`ffmpeg ${src}: ${r.stderr}`);
  return out;
}

function photo(c) {
  if (c.image) {
    const img = rel(c.image);
    return NO_BROWSER.test(img) ? ffmpegFrame(img, path.join(WORK, `${c.id}-foto.png`)) : img;
  }
  if (!c.base) throw new Error(`${c.id}: informe image ou base + at`);
  const base = path.isAbsolute(c.base) ? c.base : path.join(ROOT, c.base);
  return ffmpegFrame(base, path.join(WORK, `${c.id}-frame.png`), c.at || 0);
}

function background(c) {
  if (!c.background) return null;
  const src = rel(c.background);
  if (VIDEO.test(src)) return ffmpegFrame(src, path.join(WORK, `${c.id}-fundo.png`), c.bgAt || 0);
  return NO_BROWSER.test(src) ? ffmpegFrame(src, path.join(WORK, `${c.id}-fundo.png`)) : src;
}

function python() {
  const c = [process.env.CLIPFORGE_PYTHON, path.join(ROOT, '.venv/Scripts/python.exe'), path.join(ROOT, '.venv/bin/python')];
  return c.find(x => x && fs.existsSync(x)) || 'python';
}

function cutout(c, img) {
  // scripts/recorte/matte.py --still (RVM, cached by content): RGBA at 1080 px wide, same aspect as the photo
  const o = c.cutout === true ? {} : c.cutout;
  const out = path.join(WORK, `${c.id}-recorte.png`);
  const args = [path.join(MODULE, 'scripts', 'recorte', 'matte.py'), '--still', img, '--out', out, '--overwrite'];
  if (o.ratio) args.push('--ratio', String(o.ratio));
  if (o.levels) args.push('--levels', o.levels.join(','));
  const r = spawnSync(python(), args, { encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`recorte ${c.id}: ${(r.stderr || r.stdout || '').trim()}`);
  return out;
}

function imageSize(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', file]);
  const [w, h] = String(r.stdout).trim().split(',').map(Number);
  if (!(w > 0 && h > 0)) throw new Error(`ffprobe ${file}: tamanho inválido`);
  return [w, h];
}

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const line = s => esc(s).replace(/\*([^*]+)\*/g, '<span class="pill">$1</span>');

function html(c, img, bg) {
  const brandDir = path.join(BRANDS, c.brand);
  const brand = JSON.parse(fs.readFileSync(path.join(brandDir, 'brand.json'), 'utf8'));
  const col = brand.colors || {};
  const accent = c.accent || col.accent, pill = c.pill || col.accentDeep || accent, hi = c.hi || col.accentHi || accent;
  const font = pathToFileURL(path.join(brandDir, brand.font.file)).href;
  const logo = pathToFileURL(path.isAbsolute(c.logo) ? c.logo : path.join(brandDir, c.logo)).href;
  // the photo is drawn 1080*zoom wide whatever its pixel size, so `face` is converted to 1080 units
  const [iw, ih] = imageSize(img);
  const k = 1080 / iw;
  const z = c.zoom || cfg.zoom || 1.5, [tx, ty] = c.faceTarget || cfg.faceTarget || [540, 760];
  const fx = c.face[0] * k, fy = c.face[1] * k;
  const W = 1080 * z, H = ih * k * z;
  const free = c.faceFree || cfg.faceFree;
  const left = c.offset ? c.offset[0] : free ? tx - fx * z : Math.min(0, Math.max(1080 - W, tx - fx * z));
  const top = c.offset ? c.offset[1] : free ? ty - fy * z : Math.min(0, Math.max(1920 - H, ty - fy * z));
  // with faceFree, an edge of the photo inside the canvas fades out instead of ending in a straight line
  const fade = [top > 0 ? 'transparent 0, #000 160px' : '#000 0', top + H < 1920 ? `#000 ${H - 200}px, transparent ${H}px` : '#000 100%'];
  const mask = free && (top > 0 || top + H < 1920) ? `-webkit-mask-image: linear-gradient(to bottom, ${fade.join(', ')});` : '';
  // the face on the canvas, for textTop "auto" and the face-under-title report (half height ~16% of the photo width)
  const face = { y: top + fy * z, r: c.faceR || 0.16 * W };
  const textTop = c.textTop === 'auto' ? 'auto' : (c.textTop || 1110);
  const bgOff = c.bgOffset || [0, 0];
  const v = look(c, cfg);
  return `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: 'Brand'; src: url('${font}'); font-weight: 100 900; }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1080px; height: 1920px; background: ${v.paper}; overflow: hidden; }
body { position: relative; font-family: 'Brand', sans-serif; }
.photo { position: absolute; left: ${left}px; top: ${top}px; width: ${W}px; height: ${H}px; ${mask} }
.bg { position: absolute; left: ${bgOff[0]}px; top: ${bgOff[1]}px; width: 1080px; }
.shade { position: absolute; inset: 0;${v.shade} }
.edge { position: absolute; left: 0; right: 0; top: 1060px; height: 4px;
  background: ${v.edge}; opacity: .55; }
.logo { position: absolute; ${v.logoBox} top: 262px; height: ${c.logoH || 74}px; display: flex; justify-content: ${v.logoAlign}; }
.logo img { height: 100%; filter: drop-shadow(0 4px 18px rgba(0,0,0,.6)); }
.text { position: absolute; left: ${v.left}px; right: ${v.right}px; top: ${textTop === 'auto' ? 1110 : textTop}px; text-align: ${v.align}; }
.kicker { display: inline-flex; align-items: center; gap: 18px; color: ${hi}; font-weight: 700; font-size: 40px;
  letter-spacing: 1px; text-transform: uppercase; margin-bottom: 26px; }
.kicker::before, .kicker::after { content: ''; width: 46px; height: 4px; border-radius: 2px; background: ${accent}; }
.title { ${v.title}
  text-shadow: ${v.titleShadow}; }
.title div { white-space: nowrap; }
.pill { display: inline-block; background: ${pill}; color: ${v.pillInk}; padding: 0 .2em .04em; border-radius: .2em;
  line-height: 1.05; box-shadow: 0 10px 34px rgba(0,0,0,.55); text-shadow: none; }
${guias ? `.g { position: absolute; pointer-events: none; }
.crop { left: 0; right: 0; top: 240px; height: 1440px; outline: 4px dashed #0f0; }
.ui { background: rgba(255,0,255,.22); }
.face { left: ${540 - 6}px; top: ${Math.round(face.y - face.r)}px; width: 12px; height: ${Math.round(2 * face.r)}px; background: rgba(0,255,0,.45); }` : ''}
</style></head><body>
${bg ? `<img class="bg" src="${pathToFileURL(bg).href}">` : ''}
<img class="photo" src="${pathToFileURL(img).href}">
<div class="shade"></div><div class="edge"></div>
<div class="logo"><img src="${logo}"></div>
<div class="text">${c.kicker ? `<div class="kicker">${esc(c.kicker)}</div>` : ''}
<div class="title">${c.lines.map(l => `<div>${line(l)}</div>`).join('')}</div></div>
${guias ? `<div class="g crop"></div><div class="g ui" style="left:0;right:0;top:0;height:220px"></div>
<div class="g ui" style="left:0;right:0;top:1500px;bottom:0"></div><div class="g ui" style="left:940px;right:0;top:1000px;height:500px"></div>
<div class="g face"></div>` : ''}
<script>
document.fonts.ready.then(() => {
  const t = document.querySelector('.title'); let s = ${v.size};
  while ([...t.children].some(d => d.scrollWidth > ${v.width}) && s > ${v.minSize}) { s -= 2; t.style.fontSize = s + 'px'; }
  const box = document.querySelector('.text'), h = box.getBoundingClientRect().height;
  const face = ${JSON.stringify(face)}, minTop = 262 + ${c.logoH || 74} + 30, gap = 40;
  const hits = y => y < face.y + face.r && y + h > face.y - face.r;
  if (${JSON.stringify(textTop)} === 'auto' && hits(1110)) {
    // above the face when it fits under the logo, else below it inside the Reels bottom band (1500)
    const above = face.y - face.r - gap - h, below = face.y + face.r + gap;
    const y = above >= minTop ? above : (below + h <= 1500 ? below : 1110);
    box.style.top = Math.round(y) + 'px';
    document.body.dataset.moved = y === 1110 ? 'none' : (y === above ? 'up' : 'down');
  }
  document.body.dataset.faceHit = hits(box.getBoundingClientRect().top) ? '1' : '0';
  // the ink of the title, not its box: a short line at the left of a wide area is under no button
  const range = document.createRange();
  document.body.dataset.underButtons = [...t.children].some(d => {
    range.selectNodeContents(d); const r = range.getBoundingClientRect();
    return r.right > 940 && r.bottom > 1000 && r.top < 1500;
  }) ? '1' : '0';
  document.body.dataset.ready = '1';
});
</script></body></html>`;
}

(async () => {
  const exe = browserPath();
  if (!exe) throw new Error('Chrome/Edge não encontrado (defina CHROME_PATH)');
  const browser = await puppeteer.launch({ executablePath: exe, headless: true, args: ['--allow-file-access-from-files'] });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
    for (const c of covers) {
      c.id = c.id || 'capa';
      const out = guias ? path.join(WORK, `${c.id}-guias.jpg`) : rel(c.out);
      if (!guias && fs.existsSync(out)) throw new Error(`não sobrescreve: ${out}`);
      if (!guias && c.outAbs && fs.existsSync(c.outAbs)) throw new Error(`não sobrescreve: ${c.outAbs}`);
      const file = path.join(WORK, `${c.id}.html`);
      const img = photo(c);
      fs.writeFileSync(file, html(c, c.cutout ? cutout(c, img) : img, background(c)));
      await page.goto(pathToFileURL(file).href, { waitUntil: 'networkidle0' });
      await page.waitForSelector('body[data-ready="1"]');
      const box = await page.$eval('.text', e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom]; });
      const flags = await page.$eval('body', b => ({ ...b.dataset }));
      if (flags.moved === 'up' || flags.moved === 'down') console.log(`${c.id}: texto ${flags.moved === 'up' ? 'subiu' : 'desceu'} para fora do rosto (textTop auto)`);
      if (flags.faceHit === '1') console.warn(`! ${c.id}: o rosto cai sob o título; use "textTop": "auto", "faceFree" com "faceTarget" ou "offset"`);
      fs.mkdirSync(path.dirname(out), { recursive: true });
      await page.screenshot({ path: out, type: 'jpeg', quality: 93 });
      console.log(`${c.id}: texto y ${Math.round(box[0])}–${Math.round(box[1])} -> ${out}`);
      if (box[0] < 240 || box[1] > 1500) console.warn(`! ${c.id}: texto fora do recorte 3:4 / faixa de baixo do Reels`);
      if (flags.underButtons === '1') console.warn(`! ${c.id}: o título entra na coluna de botões do Reels (x 940 em diante, y 1000 a 1500)`);
      if (!guias && c.outAbs) {
        fs.mkdirSync(path.dirname(c.outAbs), { recursive: true });
        fs.copyFileSync(out, c.outAbs); console.log(`cópia -> ${c.outAbs}`);
      }
    }
  } finally { await browser.close(); }
})().catch(e => { console.error(e.message || e); process.exit(1); });
