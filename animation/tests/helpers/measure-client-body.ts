// Measures what each client covers and writes tests/helpers/client-body.json, read by person-caption.ts:
//   node tests/helpers/measure-client-body.ts
// Run it again only when the drawing of a client changes. It needs the browser of the renderer: the clients are a canvas.
//
// The file has, by client and by state, the reach of the drawing beside its middle (facing right) by band of 20 units from
// the floor up. A state includes the way to it from every other one. `reaching` is every state with the front arm straight up:
// the body without the arm, which the test adds where the hand goes.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { CLIENTS } from '../../src/elements/character/client/manifest.ts';
import { packageRoot } from './fixtures.ts';

const PAGE = `
import { CAST, frameOf, paint } from './src/elements/character/client/paint.ts';
const MOODS = ['worried', 'talking', 'listening', 'relieved'];
const place = { x: 400, y: 600, scale: 1, left: false };
window.measure = (who, band) => {
  const box = frameOf(place);
  const canvas = Object.assign(document.createElement('canvas'), { width: box.width, height: box.height });
  const context = canvas.getContext('2d', { willReadFrequently: true });
  const { arm } = CAST[who].look;
  const cell = CAST[who].look.cell ?? 1;
  const up = { x: arm.x * cell, y: (arm.y - arm.length) * cell, amount: 1 };
  return Object.fromEntries([...MOODS.map((mood) => [mood, [mood], undefined]), ['reaching', MOODS, up]].map(([name, states, reach]) => {
    const rows = [];
    for (const mood of states) for (const from of MOODS) for (let frame = 20; frame <= 80; frame += from === mood ? 4 : 3) {
      const moods = from === mood ? [{ at: 0, mood }] : [{ at: 0, mood: from }, { at: 20, mood }];
      paint(context, who, { moods, frame, fps: 30, mouth: mood === 'talking' ? 0.8 : 0, beat: mood === 'talking' ? 1 : 0, graphite: false, reach }, place);
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
      for (let y = 0; y < canvas.height; y++) {
        const row = Math.floor((place.y - y - box.top) / band);
        if (row < 0) continue;
        const seen = (x) => data[(y * canvas.width + x) * 4 + 3] > 40;
        let [left, right] = [0, canvas.width - 1];
        while (left <= right && !seen(left)) left++;
        if (left > right) continue;
        while (!seen(right)) right--;
        const wide = (rows[row] ??= [Infinity, -Infinity]);
        wide[0] = Math.min(wide[0], left + box.left - place.x);
        wide[1] = Math.max(wide[1], right + box.left - place.x);
      }
    }
    return [name, rows];
  }));
};`;

const BAND = 20;
const render = createRequire(join(packageRoot, 'render', 'package.json'));
const { chromiumArgs } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'flags.mjs')).href);
const browser = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' }).trim().split('\n').pop()!);
if (browser.status !== 'present') throw new Error('chrome-headless-shell ausente (scripts/setup-animation.ps1)');
const bundle = await build({ absWorkingDir: packageRoot, stdin: { contents: PAGE, resolveDir: packageRoot, loader: 'js' }, bundle: true, write: false, format: 'iife', platform: 'browser' });
const work = mkdtempSync(join(tmpdir(), 'clipforge-client-body-'));
const instance = await render('puppeteer-core').launch({ executablePath: browser.executablePath, headless: 'shell', pipe: true, args: chromiumArgs({ gpuMode: 'software', beginFrame: false }) });
try {
  writeFileSync(join(work, 'page.js'), bundle.outputFiles[0].text);
  writeFileSync(join(work, 'index.html'), '<!doctype html><meta charset="utf-8"><body><script src="page.js"></script></body>');
  const page = await instance.newPage();
  await page.goto(pathToFileURL(join(work, 'index.html')).href);
  const lines: string[] = [];
  for (const who of CLIENTS) {
    const measured = (await page.evaluate((name: string, band: number) => (window as any).measure(name, band), who, BAND)) as Record<string, unknown>;
    lines.push(`  ${JSON.stringify(who)}: {\n${Object.entries(measured).map(([mood, rows]) => `    ${JSON.stringify(mood)}: ${JSON.stringify(rows)}`).join(',\n')}\n  }`);
  }
  writeFileSync(join(packageRoot, 'tests', 'helpers', 'client-body.json'), `{\n${lines.join(',\n')}\n}\n`);
} finally {
  await instance.close();
  rmSync(work, { recursive: true, force: true });
}
