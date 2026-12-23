// Corners of a text that is not upright (opt-in: `npm run test:tilted-text`, CPU only): the measurement of the layout
// lint in the real browser, on a page made here. A rotated and a projected label sit each on its own light plate over a
// dark ground. The upright box around them reaches the dark ground, which the slanted line never touches.
// On the same page, what is behind a caption is read by what is drawn: an L has a big box and little in it.
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { textContrast } from '../../src/lint/analyze.ts';
import { withQuads, withStrokeQuad } from '../../src/lint/math.ts';
import type { MeasuredObject, MeasuredStroke, MeasuredText, PixelImage, Quad } from '../../src/lint/types.ts';
import { packageRoot } from '../../scripts/lib/example-input.ts';

const load = (file: string) => import(pathToFileURL(join(packageRoot, 'render', 'lib', file)).href);
const [{ captureFrame, evaluate, launchBrowser, openPage }, { chromiumArgs }, { decodePng }, { withStrokeQuads, withTiltedQuads }] = await Promise.all(['browser.mjs', 'flags.mjs', 'png.mjs', 'lint.mjs'].map(load));

const ANGLE = -30;
const composition = { scenes: [{ id: 's', kind: 'template' }] };
const label = 'position:absolute;display:flex;align-items:center;justify-content:center;width:420px;height:80px;background:#f4f4f4;color:#111;font:700 60px Arial';
const box = 'position:absolute;margin:0;box-sizing:border-box;width:200px;height:100px';
const page = `<!doctype html><body style="margin:0;background:#000"><div data-cf-root style="position:relative;width:1080px;height:1920px;background:#101010"><div data-cf-scene="s">
<div style="${label};left:200px;top:500px;transform:rotate(${ANGLE}deg)"><span data-cf-text="/turned">BACKUP</span></div>
<div style="${label};left:300px;top:1100px;transform:perspective(500px) rotateY(50deg) rotateZ(20deg)"><span data-cf-text="/projected">BACKUP</span></div>
<div style="${label};left:300px;top:1500px"><span data-cf-text="/upright">BACKUP</span></div>
<p style="${box};left:700px;top:300px;transform:rotate(45deg);border:4px solid red"></p>
<b style="${box};left:700px;top:500px;transform:rotateX(60deg);border-top:4px solid red"></b>
<i style="${box};left:700px;top:700px;transform:rotateX(60deg);border-left:4px solid red"></i>
<svg viewBox="0 0 200 100" style="position:absolute;left:100px;top:100px;width:400px;height:200px;transform:perspective(500px) rotateX(60deg)">
<line x1="100" y1="4" x2="101" y2="4" stroke="red" stroke-width="4"/><path d="M100 96h1" fill="none" stroke="red" stroke-width="4"/></svg>
<svg viewBox="0 0 1080 1920" style="position:absolute;left:0;top:0;width:1080px;height:1920px"><g data-cf-object="ele" data-cf-object-at="1 2 3"><path d="M600 1000h40v560h360v40H600z"/></g><g data-cf-object="chapa"><path d="M600 1700h400v100H600z"/></g></svg>
<div data-cf-object="rosto" data-cf-object-key data-cf-object-box="10 20 30 40" style="position:absolute;left:800px;top:900px;width:200px;height:100px"></div>
<div style="position:absolute;left:700px;top:1200px;font:700 60px Arial;color:#111"><span data-cf-text="/livre" data-cf-place="/livre" data-cf-role="caption">BACKUP</span></div>
<div style="position:absolute;left:700px;top:1715px;font:700 60px Arial;color:#111"><span data-cf-text="/chapa" data-cf-place="/chapa" data-cf-role="caption">BACKUP</span></div>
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
  const { texts: measured, strokes: rawStrokes, objects } = (await evaluate(session, 'window.__clipforgeLint.measure()')) as { texts: MeasuredText[]; strokes: MeasuredStroke[]; objects: MeasuredObject[] };
  const strokes = (await withStrokeQuads(session, rawStrokes, { withStrokeQuad })) as MeasuredStroke[];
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

  // Widths known by hand: a rotation keeps the 4 px; rotateX(60°) halves what runs across the turn and keeps the rest.
  const width = (list: MeasuredStroke[], tag: string) => list.find((stroke) => stroke.tag === tag)!.width;
  for (const [tag, name, expected] of [['p', 'borda girada', 4], ['b', 'borda de cima numa placa deitada', 2], ['i', 'borda do lado numa placa deitada', 4]] as const) {
    check(Math.abs(width(strokes, tag) - expected) < 0.05, `${name}: ${width(strokes, tag).toFixed(2)} px (${expected} na conta; ${width(rawStrokes, tag).toFixed(2)} pela caixa reta)`);
  }
  // The drawing is scaled by 2 and turned 60° around its middle, 500 px from the eye. A point t px from the middle is
  // drawn at 500/(500 - t sin 60°) along the axis and at 500²·cos 60°/(…)² across it: the mean is the square root.
  for (const [tag, y] of [['line', 8], ['path', 192]] as const) {
    const t = y - 100;
    const depth = 500 - t * Math.sin(Math.PI / 3);
    const expected = 8 * Math.sqrt((500 / depth) * ((500 * 500 * 0.5) / depth ** 2));
    check(Math.abs(width(strokes, tag) - expected) < 0.05, `traço SVG em perspectiva <${tag}>: ${width(strokes, tag).toFixed(2)} px (${expected.toFixed(2)} na conta; ${width(rawStrokes, tag).toFixed(2)} sem a perspectiva)`);
  }

  const [ell, plate, face] = objects;
  check(ell.behind === undefined && ell.bounds.left === 600 && ell.bounds.right === 1000 && ell.at?.join() === '1,2,3', 'legenda no vão de um objeto em L: a caixa cobre, o desenho não');
  check(plate.behind?.['/scenes/0/props/chapa'] === 1, 'legenda toda sobre um objeto');
  check(face.key && Object.values(face.bounds).join() === '810,920,840,960', `parte que conta de um objeto: ${Object.values(face.bounds).join(', ')}`);
} finally {
  await browser.close();
  rmSync(folder, { recursive: true, force: true });
}
console.log(failures === 0 ? 'texto inclinado: ok' : `texto inclinado: ${failures} falha(s)`);
process.exitCode = failures === 0 ? 0 : 1;
