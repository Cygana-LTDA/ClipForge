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

async function main([compositor, input, output]) {
  const { document: composition, assets } = JSON.parse(await fs.readFile(input, 'utf8'));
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
    }, pathToFileURL(compositor).href, composition, assets.map(asset => ({ ...asset, url: pathToFileURL(asset.path).href })));

    encoder = spawn('ffmpeg', ['-y', '-nostdin', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'png',
      '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-threads', '2', '-preset', 'fast', '-crf', '20',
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
