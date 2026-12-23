// Pages to PNG, and pictures side by side on a contact sheet, with the browser and the package the animation
// renderer already has (scripts/setup-animation.ps1): nothing new to install, nothing downloaded.
//
// usage:
//   node scripts/page_to_png.mjs --out FOLDER [--size 1440x900,390x844] [--full] [--wait 'CSS'] [--ms 300] PAGE...
//   node scripts/page_to_png.mjs --sheet sheet.png [--cols 4] [--cell 320] PICTURE-OR-PAGE...
//
// PAGE is a local HTML file or an address of this computer; PICTURE is PNG, JPG, WebP or SVG. Both options together
// write each page and one sheet with all of them. --wait waits for an element before the shot. Existing files are
// never overwritten. It draws by software and closes the browser at the end, on an error and on Ctrl+C.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PICTURE = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml' };

class UsageError extends Error {}

export function parse(argv) {
  const options = { sizes: [[1440, 900]], cols: 4, cell: 320, ms: 300, full: false, items: [] };
  const value = (name, i) => {
    if (argv[i + 1] === undefined) throw new UsageError(`falta o valor de ${name}`);
    return argv[i + 1];
  };
  const whole = (name, text, max) => {
    const number = Number(text);
    if (!Number.isInteger(number) || number < 0 || number > max) throw new UsageError(`${name} inválido: ${text}`);
    return number;
  };
  for (let i = 0; i < argv.length; i++) {
    const name = argv[i];
    if (name === '--full') options.full = true;
    else if (name === '--out' || name === '--sheet' || name === '--wait') options[name.slice(2)] = value(name, i++);
    else if (name === '--cols' || name === '--cell') options[name.slice(2)] = Math.max(1, whole(name, value(name, i++), 4000));
    else if (name === '--ms') options.ms = whole(name, value(name, i++), 60_000);
    else if (name === '--size') {
      options.sizes = value(name, i++).split(',').map(text => {
        const size = /^(\d{2,4})x(\d{2,4})$/.exec(text);
        if (!size) throw new UsageError(`tamanho inválido: ${text} (use 1440x900)`);
        return [Number(size[1]), Number(size[2])];
      });
    } else if (name.startsWith('--')) throw new UsageError(`opção desconhecida: ${name}`);
    else options.items.push(name);
  }
  if (!options.items.length) throw new UsageError('diga as páginas ou as imagens');
  if (!options.out && !options.sheet) throw new UsageError('diga --out PASTA, --sheet ARQUIVO ou os dois');
  return options;
}

// {address, label} of a page, {picture, label} of an image file.
export function source(item) {
  if (/^https?:\/\//i.test(item)) {
    const url = new URL(item);
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)) throw new UsageError(`só páginas deste computador: ${item}`);
    return { address: url.href, label: (url.pathname + url.hash).replace(/[^\w-]+/g, '-').replace(/^-+|-+$/g, '') || 'pagina' };
  }
  const file = path.resolve(item);
  if (!existsSync(file)) throw new UsageError(`não existe: ${item}`);
  const label = path.basename(file, path.extname(file));
  return PICTURE[path.extname(file).toLowerCase()] ? { picture: file, label } : { address: pathToFileURL(file).href, label };
}

const escaped = text => text.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);

export function sheetHtml(pictures, cols, cell) {
  const cells = pictures.map(({ label, data }) => `<figure><img src="${data}"><figcaption>${escaped(label)}</figcaption></figure>`);
  return `<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:16px;background:#1b1c20;display:grid;gap:16px;
grid-template-columns:repeat(${Math.min(cols, pictures.length)},${cell}px);width:max-content;font:13px "Segoe UI",sans-serif;color:#e8e8ea}
figure{margin:0}img{width:100%;display:block;background:#fff}figcaption{padding:6px 2px 0;overflow-wrap:anywhere}</style>${cells.join('')}`;
}

function save(file, bytes) {
  mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  writeFileSync(file, bytes, { flag: 'wx' });
  console.log(file);
}

async function launch() {
  const places = [root];
  try {                                       // a worktree without node_modules uses the main checkout's
    places.push(path.dirname(execFileSync('git', ['-C', root, 'rev-parse', '--path-format=absolute', '--git-common-dir'], { encoding: 'utf8' }).trim()));
  } catch { /* outside Git */ }
  const home = places.find(place => existsSync(path.join(place, 'animation', 'render', 'node_modules', 'puppeteer-core')));
  const config = path.join(homedir(), '.cache', 'clipforge', 'chrome-headless-shell', 'browser.json');
  if (!home || !existsSync(config)) throw new UsageError('falta o navegador do renderer: scripts/setup-animation.ps1');
  const { default: puppeteer } = await import(pathToFileURL(createRequire(path.join(home, 'animation', 'render', 'package.json')).resolve('puppeteer-core')).href);
  return puppeteer.launch({ executablePath: JSON.parse(readFileSync(config, 'utf8')).executable.path, headless: 'shell',
    args: ['--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files'] });
}

export async function main(argv) {
  const options = parse(argv);
  const sources = options.items.map(source);
  const planned = [];
  for (const one of sources) {
    if (one.picture) planned.push(one);
    else for (const [width, height] of options.sizes) {
      const label = options.sizes.length > 1 ? `${one.label}-${width}x${height}` : one.label;
      planned.push({ ...one, label, width, height, file: options.out && path.join(options.out, `${label}.png`) });
    }
  }
  const files = [...planned.map(one => one.file), options.sheet].filter(Boolean);
  const twice = files.find((file, i) => files.indexOf(file) !== i);
  if (twice) throw new UsageError(`duas páginas dariam o mesmo arquivo: ${twice}`);
  const taken = files.find(existsSync);
  if (taken) throw new UsageError(`já existe, e nada é sobrescrito: ${taken}`);
  const browser = await launch();
  const stop = () => void browser.close().finally(() => process.exit(130));
  process.once('SIGINT', stop);
  try {
    const pictures = [];
    for (const one of planned) {
      let bytes;
      if (one.picture) bytes = readFileSync(one.picture);
      else {
        const page = await browser.newPage();
        await page.setViewport({ width: one.width, height: one.height });
        const answer = await page.goto(one.address, { waitUntil: 'load', timeout: 30_000 });
        if (answer && !answer.ok() && !one.address.startsWith('file:')) throw new Error(`${one.address} respondeu ${answer.status()}`);
        if (options.wait) await page.waitForSelector(options.wait, { visible: true, timeout: 30_000 });
        await page.evaluate(() => document.fonts.ready.then(() => undefined));
        await new Promise(resolve => setTimeout(resolve, options.ms));
        bytes = await page.screenshot({ type: 'png', fullPage: options.full });
        await page.close();
        if (one.file) save(one.file, bytes);
      }
      const type = one.picture ? PICTURE[path.extname(one.picture).toLowerCase()] : 'image/png';
      if (options.sheet) pictures.push({ label: one.label, data: `data:${type};base64,${Buffer.from(bytes).toString('base64')}` });
    }
    if (options.sheet) {
      const page = await browser.newPage();
      await page.setViewport({ width: 16 + Math.min(options.cols, pictures.length) * (options.cell + 16), height: 600 });
      await page.setContent(sheetHtml(pictures, options.cols, options.cell), { waitUntil: 'load' });
      save(options.sheet, await page.screenshot({ type: 'png', fullPage: true }));
    }
  } finally {
    process.off('SIGINT', stop);
    await browser.close();
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).catch(error => {
    console.error(error instanceof UsageError ? error.message : `falhou: ${error.message}`);
    process.exitCode = error instanceof UsageError ? 2 : 1;
  });
}
