import assert from 'node:assert/strict';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const output = fileURLToPath(new URL('../../../artifacts/milestone-0b/', import.meta.url));
const require = createRequire(resolve(output, 'tools/package.json'));
const { chromium } = require('playwright-core');
const url = process.env.CLIPFORGE_SPIKE_URL ?? 'http://127.0.0.1:5181';
if (new URL(url).hostname !== '127.0.0.1') throw new Error('Use a loopback URL for the spike.');
const chrome = [
  process.env.CHROME_EXECUTABLE,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium',
].find(path => path && existsSync(path));
if (!chrome) throw new Error('Set CHROME_EXECUTABLE to a local Chromium, Chrome or Edge executable.');

function stats(samples) {
  const sorted = [...samples].sort((a, b) => a - b);
  const percentile = value => Number(sorted[Math.ceil(sorted.length * value) - 1].toFixed(2));
  return { samples: sorted.length, median: percentile(0.5), p95: percentile(0.95), max: percentile(1) };
}

async function jump(page, target) {
  const scene = page.getByRole('spinbutton', { name: 'Número da cena' });
  await scene.fill(String(target));
  await scene.press('Enter');
}

async function awaitFrame(page, time) {
  const handle = await page.waitForFunction(target => {
    const metric = document.querySelector('[data-seek-ms]');
    if (metric && Math.abs(Number(metric.dataset.sourceTime) - target) < 1e-6) return metric.dataset;
  }, time);
  const { mediaTime, seekMs } = await handle.jsonValue();
  await handle.dispose();
  assert.ok(Math.abs(Number(mediaTime) - time) <= 1 / 24 + 1e-5, 'Presented time is within one frame');
  return Number(seekMs);
}

async function freshScroll(page, fraction) {
  return page.getByRole('region', { name: 'Janela da linha do tempo' }).evaluate(async (node, fraction) => {
    const tracks = node.querySelector('.tracks');
    const before = tracks.querySelector('[data-timeline-item]');
    const ms = performance.now();
    const result = new Promise((resolve, reject) => {
      const observer = new MutationObserver(() => {
        if (tracks.querySelector('[data-timeline-item]') === before) return;
        clearTimeout(timeout);
        observer.disconnect();
        requestAnimationFrame(() => resolve(performance.now() - ms));
      });
      const timeout = setTimeout(() => {
        observer.disconnect();
        reject(new Error('The visible window did not update'));
      }, 2000);
      observer.observe(tracks, { subtree: true, childList: true });
    });
    node.scrollLeft = (node.scrollWidth - node.clientWidth) * fraction;
    return result;
  }, fraction);
}

async function tabTo(page, destination) {
  for (let attempt = 0; attempt < 30; attempt++) {
    if (await destination.evaluate(element => document.activeElement === element)) return;
    await page.keyboard.press('Tab');
  }
  throw new Error(`Focus did not reach ${destination}`);
}

async function measureProject(page, minutes) {
  const finalScene = minutes * 12;
  await page.goto(`${url}/?minutes=${minutes}#timeline`);
  const timeline = page.getByRole('region', { name: 'Janela da linha do tempo' });
  const seek = [];
  for (const scene of [2, finalScene, 4, finalScene - 1, 9, 11, 13, 2]) {
    await jump(page, scene);
    seek.push(await awaitFrame(page, ((scene - 1) % 3) * 5));
  }
  const scroll = [];
  const clips = [];
  for (const fraction of [0.24, 0.56, 0.81, 0.96, 0.13, 0.72, 0.02]) {
    scroll.push(await freshScroll(page, fraction));
    clips.push(await timeline.locator('[data-timeline-item]').count());
  }
  assert.ok(Math.max(...clips) < 150, 'Timeline DOM does not grow with the total cue count');
  await page.getByRole('link', { name: 'Story view' }).click();
  const story = page.getByRole('list', { name: 'Cenas do roteiro' });
  await jump(page, finalScene - 1);
  await story.getByRole('button', { name: new RegExp(`Cena ${finalScene - 1} `) }).waitFor();
  const visibleStoryRows = await story.getByRole('listitem').count();
  assert.ok(visibleStoryRows < 20, 'Story DOM remains windowed near the end');
  return { minutes, scenes: finalScene, cues: minutes * 120, maxTimelineNodes: Math.max(...clips), visibleStoryRows, seekMs: stats(seek), scrollToPaintMs: stats(scroll) };
}

async function verifyKeyboard(page) {
  await page.goto(`${url}/?minutes=30#story`);
  const sceneField = page.getByRole('spinbutton', { name: 'Número da cena' });
  const current = page.getByRole('region', { name: 'Sequência' }).getByRole('status');
  await tabTo(page, sceneField);
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type('173');
  await page.keyboard.press('Enter');
  assert.match(await current.textContent(), /Cena 173 .* Processo/);
  assert.equal(new URL(page.url()).searchParams.get('scene'), '173');

  const story = page.getByRole('list', { name: 'Cenas do roteiro' });
  await tabTo(page, story.getByRole('button', { name: /Cena 173 / }));
  await page.keyboard.press('ArrowDown');
  assert.match(await current.textContent(), /Cena 174 /);
  await page.keyboard.press('ArrowUp');
  assert.match(await current.textContent(), /Cena 173 .* Processo/);

  const assetField = page.getByRole('combobox', { name: 'Asset da biblioteca' });
  await tabTo(page, assetField);
  await page.keyboard.press('ArrowDown');
  assert.equal(await assetField.inputValue(), 'archive');
  const apply = page.getByRole('button', { name: 'Aplicar asset à cena' });
  await tabTo(page, apply);
  await page.keyboard.press('Enter');
  assert.match(await current.textContent(), /Cena 173 .* Arquivo/);
  await awaitFrame(page, 10);
  const storySnapshot = await page.locator('main').ariaSnapshot();
  assert.match(storySnapshot, /list "Cenas do roteiro"/);
  await page.screenshot({ path: resolve(output, 'story.png'), fullPage: true });

  await tabTo(page, page.getByRole('link', { name: 'Timeline view' }));
  await page.keyboard.press('Enter');
  const timeline = page.getByRole('region', { name: 'Janela da linha do tempo' });
  await timeline.waitFor();
  assert.equal(new URL(page.url()).hash, '#timeline');
  await timeline.getByRole('group', { name: 'Vídeo' }).getByRole('button', { name: 'Cena 173 · Arquivo' }).waitFor();
  await tabTo(page, timeline);
  await page.keyboard.press('ArrowRight');
  assert.match(await current.textContent(), /Cena 173 · 14:21 · Arquivo/);
  const frame = await awaitFrame(page, 11);
  assert.ok(frame >= 0);
  const timelineSnapshot = await page.locator('main').ariaSnapshot();
  for (const name of ['Vídeo', 'Narração', 'Música', 'Legendas']) assert.ok(timelineSnapshot.includes(`group "${name}"`));
  await page.screenshot({ path: resolve(output, 'timeline.png'), fullPage: true });
  await page.keyboard.press('End');
  assert.match(await current.textContent(), /Cena 360 · 30:00/);
  await page.keyboard.press('Home');
  assert.match(await current.textContent(), /Cena 1 · 00:00/);

  await jump(page, 173);
  const restore = page.getByRole('button', { name: 'Restaurar asset original' });
  await tabTo(page, restore);
  await page.keyboard.press('Enter');
  assert.match(await current.textContent(), /Cena 173 .* Processo/);

  await page.goto(`${url}/?minutes=30&scene=173#timeline`);
  assert.match(await current.textContent(), /Cena 173 .* Processo/, 'Deep link resolves to the selected scene');
  await page.getByRole('img', { name: 'Picos de áudio do proxy' }).waitFor();
  const thumbnails = await page.getByRole('region', { name: 'Biblioteca' }).locator('img').evaluateAll(images => Promise.all(images.map(image => image.decode())));
  assert.equal(thumbnails.length, 3, 'Three local thumbnails decode');
  writeFileSync(resolve(output, 'accessibility.txt'), `Story view\n${storySnapshot}\nTimeline view\n${timelineSnapshot}\n`);
}

mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ executablePath: chrome });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } });
  const errors = [];
  page.on('request', request => {
    if (new URL(request.url()).origin !== new URL(url).origin) errors.push(`External resource requested: ${request.url()}`);
  });
  page.on('pageerror', error => errors.push(error.message));
  await verifyKeyboard(page);
  const projects = [];
  for (const minutes of [5, 15, 30]) projects.push(await measureProject(page, minutes));
  assert.deepEqual(errors, [], 'Unexpected browser errors');
  const evidence = { browserVersion: browser.version(), viewport: '1280×1000', keyboardAndAccessibility: 'passed', projects };
  writeFileSync(resolve(output, 'browser-metrics.json'), JSON.stringify(evidence, null, 2) + '\n');
  console.log(JSON.stringify(evidence, null, 2));
} finally {
  await browser.close();
}
