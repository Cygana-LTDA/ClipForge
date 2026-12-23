// Renders a clipforge.motion-document with the same painter the preview uses (frontend/src/motion/canvas.mjs).
//
//   node motion.cjs <canvas.mjs> <input.json> <output.mp4> [--cards <dir>]
//   node motion.cjs <canvas.mjs> <input.json> <output-dir> --frames 0,45,90
//
// input.json: { document, assets: [{ id, kind, path }], fonts?: [{ family, path }] }.
// --cards also writes one silent MP4 per scene (card-01.mp4 …) plus its last frame (card-01.png),
// in the same pass: only the frames inside an entry transition are painted a second time.
// --frames writes frame-<n>.png for a quick look without encoding a video.
const fs = require('node:fs/promises');
const { existsSync } = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const { pathToFileURL } = require('node:url');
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

function audioArgs(track, rate, file) {
  if (!track) return ['-an'];
  if (!file) throw new Error('Trilha do documento não encontrada.');
  const filters = [
    'aresample=' + rate,
    'atrim=start_sample=' + track.source + ':end_sample=' + (track.source + track.length),
    'asetpts=PTS-STARTPTS',
    'volume=' + track.volume,
  ];
  if (track.fadeIn) filters.push('afade=t=in:ss=0:ns=' + track.fadeIn);
  if (track.fadeOut) filters.push('afade=t=out:ss=' + (track.length - track.fadeOut) + ':ns=' + track.fadeOut);
  if (track.start) filters.push('adelay=' + track.start + 'S:all=1');
  filters.push('apad=whole_len=' + track.total, 'atrim=end_sample=' + track.total);
  return ['-protocol_whitelist', 'file', '-i', file, '-map', '0:v:0', '-map', '1:a:0',
    '-af', filters.join(','), '-c:a', 'aac', '-b:a', '192k', '-ar', String(rate)];
}

const USAGE = 'Uso: motion.cjs <canvas.mjs> <input.json> <saída> [--cards <pasta>] [--frames 0,30]';

function parseOptions(args) {
  const [compositor, input, output, ...rest] = args;
  if (!compositor || !input || !output) throw new Error(USAGE);
  const options = { compositor, input, output, cards: null, frames: null };
  for (let index = 0; index < rest.length; index += 2) {
    const value = rest[index + 1];
    if (!value) throw new Error(USAGE);
    if (rest[index] === '--cards') options.cards = value;
    else if (rest[index] === '--frames') options.frames = value.split(',').map(Number);
    else throw new Error(USAGE);
  }
  if (options.frames?.some(frame => !Number.isInteger(frame))) throw new Error(USAGE);
  return options;
}

// `color` of the document. Without it FFmpeg converts the RGB frames with BT.601 and leaves the file untagged, so a
// player that assumes BT.709 shows other colors; that command stays as it was because earlier exports look like that.
// "bt709" converts and tags with the same matrix. setparams stamps the frames: FFmpeg takes the tags from them.
function colorArgs(color) {
  if (color === undefined || color === null) return [];
  if (color !== 'bt709') throw new Error('Em "color", na raiz do documento, use "bt709" ou deixe o campo de fora.');
  return ['-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,' +
    'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];
}

function encoderArgs(fps, extra, output, color) {
  return ['-y', '-nostdin', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png',
    '-i', 'pipe:0', ...extra, ...colorArgs(color), '-c:v', 'libx264', '-threads', '2', '-preset', 'fast', '-crf', '20',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', output];
}

// One FFmpeg process per output. Frames arrive as PNG on stdin; a write waits for the pipe.
function startEncoder(fps, extra, output, color) {
  const child = spawn('ffmpeg', encoderArgs(fps, extra, output, color), { stdio: ['pipe', 'ignore', 'inherit'], windowsHide: true });
  const closed = once(child, 'close');
  // Keep an early process error from going unhandled while Chromium is drawing.
  closed.catch(() => {});
  child.stdin.on('error', () => {});
  return {
    write: buffer => new Promise((resolve, reject) => child.stdin.write(buffer, error => error ? reject(error) : resolve())),
    async finish() {
      child.stdin.end();
      const [code] = await closed;
      if (code !== 0) throw new Error('FFmpeg não conseguiu codificar a composição.');
    },
    async kill() {
      if (child.exitCode === null && child.signalCode === null) child.kill();
      await closed.catch(() => {});
    },
  };
}

async function main(args) {
  const options = parseOptions(args);
  const { document: composition, assets, fonts = [] } = JSON.parse(await fs.readFile(options.input, 'utf8'));
  colorArgs(composition.color); // refuses an unknown value before Chromium opens
  const painterUrl = pathToFileURL(options.compositor).href;
  const { audioPlan, frameSize, AUDIO_RATE, FPS } = await import(painterUrl);
  const size = frameSize(composition);
  const track = audioPlan(composition);
  const audio = assets.find(asset => asset.kind === 'audio' && asset.id === composition.audio?.assetId);
  const visual = assets.filter(asset => asset.kind !== 'audio');
  // Font bytes travel inline, so loading does not depend on file:// font fetches in Chromium.
  const faces = await Promise.all(fonts.map(async font =>
    ({ family: font.family, data: (await fs.readFile(font.path)).toString('base64') })));
  const html = options.input + '.html';
  await fs.writeFile(html, '<!doctype html><meta charset="utf-8"><canvas width="' + size.width + '" height="' + size.height + '"></canvas>');
  let browser;
  const encoders = [];
  try {
    browser = await puppeteer.launch({
      executablePath: browserPath(), headless: true,
      args: ['--allow-file-access-from-files', '--force-color-profile=srgb'],
    });
    const page = await browser.newPage();
    await page.goto(pathToFileURL(html).href);
    await page.evaluate(async (moduleUrl, data, files, fontFaces) => {
      const painter = await import(moduleUrl);
      const canvas = document.querySelector('canvas');
      const media = new Map();
      for (const asset of files) media.set(asset.id, await painter.loadMedia(asset.kind, asset.url, false));
      await painter.loadFonts(fontFaces.map(face => ({
        family: face.family, source: Uint8Array.from(atob(face.data), char => char.charCodeAt(0)).buffer,
      })));
      // A missing face would silently fall back to Arial and change every measured pill.
      const loaded = new Set([...document.fonts].map(face => face.family.replace(/"/g, '')));
      const missing = painter.usedFonts(data).filter(family => !loaded.has(family));
      if (missing.length) throw new Error('Fonte não disponível no render: ' + missing.join(', '));
      await document.fonts.ready;
      const png = () => canvas.toDataURL('image/png').split(',')[1];
      window.motionFrame = async frame => { await painter.paintFrame(canvas, data, frame, media); return png(); };
      window.motionCard = async (index, relative) => {
        await painter.paintSceneFrame(canvas, data, data.scenes[index], relative, media);
        return png();
      };
    }, painterUrl, composition, visual.map(asset => ({ ...asset, url: pathToFileURL(asset.path).href })), faces);

    if (options.frames) {
      await fs.mkdir(options.output, { recursive: true });
      for (const frame of options.frames) {
        if (frame < 0 || frame >= composition.durationFrames) throw new Error('Quadro fora da composição: ' + frame);
        const png = await page.evaluate(index => window.motionFrame(index), frame);
        await fs.writeFile(path.join(options.output, 'frame-' + frame + '.png'), Buffer.from(png, 'base64'));
      }
      return;
    }

    const full = startEncoder(FPS, audioArgs(track, AUDIO_RATE, audio?.path), options.output, composition.color);
    encoders.push(full);
    const scenes = options.cards ? composition.scenes ?? [] : [];
    if (options.cards) await fs.mkdir(options.cards, { recursive: true });
    let frame = 0;
    // Without cards the loop runs once over the whole duration, as before.
    for (let index = 0; index < Math.max(1, scenes.length); index++) {
      const scene = scenes[index];
      const length = scene ? scene.durationFrames : composition.durationFrames;
      const name = 'card-' + String(index + 1).padStart(2, '0');
      const card = scene && startEncoder(FPS, ['-an'], path.join(options.cards, name + '.mp4'), composition.color);
      if (card) encoders.push(card);
      let last;
      for (let relative = 0; relative < length; relative++, frame++) {
        const png = Buffer.from(await page.evaluate(index => window.motionFrame(index), frame), 'base64');
        await full.write(png);
        if (card) {
          // Only the incoming transition differs from the full video; the card starts with a cut.
          last = scene.transition !== 'cut' && relative < scene.transitionFrames
            ? Buffer.from(await page.evaluate((i, r) => window.motionCard(i, r), index, relative), 'base64') : png;
          await card.write(last);
        }
        if (frame % 5 === 0 || frame + 1 === composition.durationFrames) process.stdout.write(String(frame + 1) + '\n');
      }
      if (card) {
        await card.finish();
        await fs.writeFile(path.join(options.cards, name + '.png'), last);
      }
    }
    await full.finish();
  } finally {
    for (const encoder of encoders) await encoder.kill();
    if (browser) await browser.close();
    await fs.rm(html, { force: true });
  }
}

if (require.main === module) {
  main(process.argv.slice(2)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = { encoderArgs };
