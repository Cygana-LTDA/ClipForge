// Corners of a text that is not upright (opt-in: `npm run test:tilted-text`, CPU only): the measurement of the layout
// lint in the real browser, on a page made here. A rotated and a projected label sit each on its own light plate over a
// dark ground. The upright box around them reaches the dark ground, which the slanted line never touches.
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { textContrast } from '../../src/lint/analyze.ts';
import { withQuads } from '../../src/lint/math.ts';
import type { MeasuredText, PixelImage, Quad } from '../../src/lint/types.ts';
import { packageRoot } from '../../scripts/lib/example-input.ts';

const load = (file: string) => import(pathToFileURL(join(packageRoot, 'render', 'lib', file)).href);
const [{ captureFrame, evaluate, launchBrowser, openPage }, { chromiumArgs }, { decodePng }, { withTiltedQuads }] = await Promise.all(['browser.mjs', 'flags.mjs', 'png.mjs', 'lint.mjs'].map(load));

const ANGLE = -30;
const composition = { scenes: [{ id: 's', kind: 'template' }] };
const label = 'position:absolute;display:flex;align-items:center;justify-content:center;width:420px;height:80px;background:#f4f4f4;color:#111;font:700 60px Arial';
const page = `<!doctype html><body style="margin:0;background:#000"><div data-cf-root style="position:relative;width:1080px;height:1920px;background:#101010"><div data-cf-scene="s">
<div style="${label};left:200px;top:500px;transform:rotate(${ANGLE}deg)"><span data-cf-text="/turned">BACKUP</span></div>
<div style="${label};left:300px;top:1100px;transform:perspective(500px) rotateY(50deg) rotateZ(20deg)"><span data-cf-text="/projected">BACKUP</span></div>
<div style="${label};left:300px;top:1500px"><span data-cf-text="/upright">BACKUP</span></div>
</div></div></body>`;

let failures = 0;
const check = (ok: boolean, message: string) => {
  if (!ok) failures++;
  console.log(`${ok ? 'ok    ' : 'FALHOU'} ${message}`);
};

const browserInfo = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' }).trim().split('\n').pop()!);
if (!existsSync(browserInfo.executablePath)) throw new Error('chrome-headless-shell ausente: rode scripts/setup-animation.ps1.');
const hooks = (await build({ absWorkingDir: packageRoot, stdin: { contents: "import { installLintHooks } from './src/lint/install.ts'; installLintHooks(window, window.composition);", resolveDir: packageRoot }, bundle: true, write: false, format: 'iife', logLevel: 'silent' })).outputFiles[0].text;
const folder = mkdtempSync(join(tmpdir(), 'clipforge-tilted-'));
const browser = await launchBrowser({ executablePath: browserInfo.executablePath, args: chromiumArgs({ gpuMode: 'software', beginFrame: false }), userDataDir: join(folder, 'profile') });
try {
  const file = join(folder, 'page.html');
  writeFileSync(file, page);
  const { page: tab, session } = await openPage(browser, { beginFrame: false, deviceScaleFactor: 1 });
  await tab.goto(pathToFileURL(file).href);
  await evaluate(session, `window.composition = ${JSON.stringify(composition)}; ${hooks}`);
  const measured = (await evaluate(session, 'window.__clipforgeLint.measure()')).texts as MeasuredText[];
  const texts = (await withTiltedQuads(session, measured, { withQuads })) as MeasuredText[];
  await evaluate(session, 'window.__clipforgeLint.setTextHidden(true)');
  const background = decodePng(await captureFrame(session, { method: 'captureScreenshot', format: 'png', width: 1080, height: 1920, where: {} })) as PixelImage;
  const [turned, projected, upright] = ['/turned', '/projected', '/upright'].map((prop) => texts.find((text) => text.prop === prop)!);
  const before = (text: MeasuredText) => textContrast({ ...text, quads: undefined }, 1, background)!;
  const after = (text: MeasuredText) => textContrast(text, 1, background)!;

  check(!upright.quads && !upright.tilted, 'texto reto não muda de medida');
  check(turned.quads?.length === 1 && projected.quads?.length === 1, 'uma linha, um quadrilátero');
  // The rotated line is the upright one turned around the centre of its plate.
  const [line] = upright.lines;
  const [cx, cy] = [410, 540];
  const radians = (ANGLE * Math.PI) / 180;
  const corners = [[line.left, line.top], [line.right, line.top], [line.right, line.bottom], [line.left, line.bottom]].map(([x, y]) => [x - 510, y - 1540]);
  const off = corners.map(([x, y], i) => Math.hypot(cx + x * Math.cos(radians) - y * Math.sin(radians) - (turned.quads as Quad[])[0][i].x, cy + x * Math.sin(radians) + y * Math.cos(radians) - (turned.quads as Quad[])[0][i].y));
  check(Math.max(...off) <= 1, `cantos do texto girado a ${Math.max(...off).toFixed(2)} px da conta`);
  check(Math.abs(turned.fontSize - 60) < 1, `corpo do texto girado: ${turned.fontSize.toFixed(1)} px (60 no CSS; ${measured.find((text) => text.prop === '/turned')!.fontSize.toFixed(1)} pela caixa reta)`);
  for (const [name, text] of [['girado', turned], ['em perspectiva', projected]] as const) {
    check(before(text) < 4.5 && after(text) > 15, `contraste do texto ${name}: ${before(text).toFixed(2)} pela caixa reta, ${after(text).toFixed(2)} pelos cantos`);
  }
} finally {
  await browser.close();
  rmSync(folder, { recursive: true, force: true });
}
console.log(failures === 0 ? 'texto inclinado: ok' : `texto inclinado: ${failures} falha(s)`);
process.exitCode = failures === 0 ? 0 : 1;
