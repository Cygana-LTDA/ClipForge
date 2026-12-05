const fs = require('node:fs/promises');
const { existsSync } = require('node:fs');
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

async function main([compositor, input, output]) {
  const { document: composition, assets } = JSON.parse(await fs.readFile(input, 'utf8'));
  const { audioPlan, AUDIO_RATE, FPS } = await import(pathToFileURL(compositor).href);
  const track = audioPlan(composition);
  const audio = assets.find(asset => asset.kind === 'audio' && asset.id === composition.audio?.assetId);
  const visual = assets.filter(asset => asset.kind !== 'audio');
  const html = input + '.html';
  await fs.writeFile(html, '<!doctype html><meta charset="utf-8"><canvas width="1080" height="1920"></canvas>');
  let browser;
  let encoder;
  let encoderClosed;
  try {
    browser = await puppeteer.launch({
      executablePath: browserPath(), headless: true,
      args: ['--allow-file-access-from-files', '--force-color-profile=srgb'],
    });
    const page = await browser.newPage();
    await page.goto(pathToFileURL(html).href);
    await page.evaluate(async (moduleUrl, data, files) => {
      const painter = await import(moduleUrl);
      const canvas = document.querySelector('canvas');
      const media = new Map();
      for (const asset of files) media.set(asset.id, await painter.loadMedia(asset.kind, asset.url, false));
      await document.fonts.ready;
      window.motionFrame = async frame => {
        await painter.paintFrame(canvas, data, frame, media);
        return canvas.toDataURL('image/png').split(',')[1];
      };
    }, pathToFileURL(compositor).href, composition, visual.map(asset => ({ ...asset, url: pathToFileURL(asset.path).href })));

    encoder = spawn('ffmpeg', ['-y', '-nostdin', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png',
      '-i', 'pipe:0', ...audioArgs(track, AUDIO_RATE, audio?.path), '-c:v', 'libx264', '-threads', '2', '-preset', 'fast', '-crf', '20',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', output], { stdio: ['pipe', 'ignore', 'inherit'], windowsHide: true });
    encoderClosed = once(encoder, 'close');
    // Keep an early process error from going unhandled while Chromium is drawing.
    encoderClosed.catch(() => {});
    encoder.stdin.on('error', () => {});
    for (let frame = 0; frame < composition.durationFrames; frame++) {
      const png = await page.evaluate(index => window.motionFrame(index), frame);
      await new Promise((resolve, reject) => encoder.stdin.write(Buffer.from(png, 'base64'), error => error ? reject(error) : resolve()));
      if (frame % 5 === 0 || frame + 1 === composition.durationFrames) process.stdout.write(String(frame + 1) + '\n');
    }
    encoder.stdin.end();
    const [code] = await encoderClosed;
    if (code !== 0) throw new Error('FFmpeg não conseguiu codificar a composição.');
  } finally {
    if (encoder && encoder.exitCode === null && encoder.signalCode === null) encoder.kill();
    if (encoderClosed) await encoderClosed.catch(() => {});
    if (browser) await browser.close();
    await fs.rm(html, { force: true });
  }
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
