// A sheet of frames in one picture, to look at them side by side. Drawn by the browser the renderer already uses, on
// the CPU: nothing here takes the GPU or its lock.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const renderRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', 'render');

export interface SheetCell {
  label: string;
  /** Absolute path of a picture of the whole frame. */
  image: string;
  /** The same picture on black, when `image` is on white: the cell shows the silhouette, which is what is equal in the two. */
  onBlack?: string;
}

/** Width of the sheet, px: the width of a phone screen, where the sheet is opened. */
const WIDTH = 1080;
const GAP = 16;

/** Size of the frame in every cell. */
type Frame = { width: number; height: number };
const VERTICAL: Frame = { width: 1080, height: 1920 };

const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;');

export function sheetHtml(cells: readonly SheetCell[], columns: number, title: string, frame = VERTICAL, dark = false): string {
  const width = (WIDTH - GAP * (columns + 1)) / columns;
  const picture = (file: string) => `<img src="${pathToFileURL(file).href}">`;
  const items = cells.map((cell) => `<figure>${cell.onBlack ? `<div>${picture(cell.image)}${picture(cell.onBlack)}</div>` : picture(cell.image)}<figcaption>${escape(cell.label)}</figcaption></figure>`).join('');
  return (
    '<!doctype html><meta charset="utf-8"><style>' +
    `body{margin:0;padding:${GAP}px;box-sizing:border-box;width:${WIDTH}px;background:${dark ? '#0a0c10;color:#fff' : '#fff;color:#111'};font:600 30px/1.25 "Segoe UI",Arial,sans-serif}` +
    `h1{margin:0 0 ${GAP}px;font-size:36px;overflow-wrap:anywhere}main{display:grid;grid-template-columns:repeat(${columns},${width}px);gap:${GAP}px}` +
    `figure{margin:0}img{display:block;width:${width}px;height:${(width * frame.height) / frame.width}px;outline:1px solid #999}div{position:relative;isolation:isolate}div img+img{position:absolute;inset:0;mix-blend-mode:difference}figcaption{padding:6px 0 4px;overflow-wrap:anywhere}` +
    `</style><h1>${escape(title)}</h1><main>${items}</main>`
  );
}

/** Two columns for a few frames; three keep a label readable on a phone. A lying frame is too low in three. */
export const defaultColumns = (cells: number, frame = VERTICAL) => (cells <= 1 ? 1 : cells <= 4 || frame.width > frame.height ? 2 : 3);

/** Writes the sheet as PNG, or as JPEG when `out` says so. `dark` is for a sheet that somebody reads to choose from. */
export async function writeSheet(executablePath: string, cells: readonly SheetCell[], out: string, options: { title: string; columns?: number; frame?: Frame; dark?: boolean }): Promise<void> {
  await screenshotPage(executablePath, sheetHtml(cells, options.columns ?? defaultColumns(cells.length, options.frame), options.title, options.frame, options.dark), out);
}

/** The whole height of a page as wide as a phone screen, as PNG or JPEG. */
export async function screenshotPage(executablePath: string, html: string, out: string): Promise<void> {
  const puppeteer = createRequire(join(renderRoot, 'package.json'))('puppeteer-core');
  const { chromiumArgs } = await import(pathToFileURL(join(renderRoot, 'lib', 'flags.mjs')).href);
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-sheet-'));
  let browser;
  try {
    const page = join(folder, 'sheet.html');
    writeFileSync(page, html);
    browser = await puppeteer.launch({
      executablePath,
      headless: 'shell',
      pipe: true,
      args: chromiumArgs({ gpuMode: 'software', beginFrame: false }),
      defaultViewport: { width: WIDTH, height: 200, deviceScaleFactor: 1 },
    });
    const tab = await browser.newPage();
    await tab.goto(pathToFileURL(page).href);
    await tab.evaluate(() => Promise.all(Array.from(document.images, (image) => image.decode())));
    const jpeg = ['.jpg', '.jpeg'].includes(extname(out).toLowerCase());
    await tab.screenshot({ path: out, fullPage: true, type: jpeg ? 'jpeg' : 'png', ...(jpeg ? { quality: 88 } : {}) });
  } finally {
    await browser?.close().catch(() => {});
    rmSync(folder, { recursive: true, force: true });
  }
}
