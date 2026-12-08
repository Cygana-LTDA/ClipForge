// Rasterizes a local SVG (a brand-kit logo, for instance) into a transparent PNG.
//
//   node svg.cjs <input.svg> <output.png> [longest side, default 2048]
//
// The SVG is decoded as an <img> from a data URL, so Chromium runs no script inside it and fetches no
// external resource. Only the root size is read and rewritten; the drawing itself is untouched.
const fs = require('node:fs/promises');
const { existsSync } = require('node:fs');
const puppeteer = require('puppeteer-core');

function browserPath() {
  const candidates = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/chromium', '/usr/bin/google-chrome',
  ];
  const browser = candidates.find(path => path && existsSync(path));
  if (!browser) throw new Error('Chrome ou Edge não encontrado. Configure CHROME_PATH.');
  return browser;
}

async function main([input, output, side = '2048']) {
  const longest = Number(side);
  if (!input || !output || !Number.isInteger(longest) || longest < 16 || longest > 4096)
    throw new Error('Uso: svg.cjs <entrada.svg> <saída.png> [lado maior de 16 a 4096]');
  const source = await fs.readFile(input, 'utf8');
  let browser;
  try {
    browser = await puppeteer.launch({ executablePath: browserPath(), headless: true, args: ['--force-color-profile=srgb'] });
    const page = await browser.newPage();
    const png = await page.evaluate(async (text, target) => {
      const parsed = new DOMParser().parseFromString(text, 'image/svg+xml');
      const root = parsed.documentElement;
      if (parsed.querySelector('parsererror') || root.localName !== 'svg' || root.namespaceURI !== 'http://www.w3.org/2000/svg')
        throw new Error('O arquivo não é um SVG válido.');
      // Percent or em sizes have no intrinsic pixels; the viewBox then gives the proportion.
      const pixels = name => /^\s*[\d.]+(px)?\s*$/.test(root.getAttribute(name) ?? '') ? parseFloat(root.getAttribute(name)) : NaN;
      const box = (root.getAttribute('viewBox') ?? '').trim().split(/[\s,]+/).map(Number);
      let width = pixels('width');
      let height = pixels('height');
      if (!(width > 0 && height > 0)) {
        if (box.length !== 4 || !(box[2] > 0 && box[3] > 0)) throw new Error('O SVG precisa de width/height ou viewBox.');
        [width, height] = [box[2], box[3]];
      }
      if (!root.hasAttribute('viewBox')) root.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
      const scale = target / Math.max(width, height);
      const outWidth = Math.max(1, Math.round(width * scale));
      const outHeight = Math.max(1, Math.round(height * scale));
      root.setAttribute('width', String(outWidth));
      root.setAttribute('height', String(outHeight));
      const image = new Image();
      image.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(new XMLSerializer().serializeToString(root))));
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = outWidth;
      canvas.height = outHeight;
      canvas.getContext('2d').drawImage(image, 0, 0, outWidth, outHeight);
      return canvas.toDataURL('image/png').split(',')[1];
    }, source, longest);
    await fs.writeFile(output, Buffer.from(png, 'base64'));
  } finally {
    if (browser) await browser.close();
  }
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
