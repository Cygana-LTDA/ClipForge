// Installs (once) and verifies the pinned chrome-headless-shell.
//
//   node animation/render/tools/install-browser.mjs [--cache-dir <dir>] [--check]
//
// Prints JSON { status, executablePath, version, sha256 } on stdout.
// status: "present" (already installed, hash ok), "installed" (downloaded now)
// or, with --check, "missing" (exit 1). A binary with another hash is never
// overwritten: the script fails and the person decides what to delete.
//
// The binary is downloaded from Chrome for Testing by @puppeteer/browsers and
// lives outside the repository and outside OneDrive: Google's redistribution
// terms for it are unclear (docs/index.html#animacao-renderer), and sync would churn
// on ~200 MB of DLLs.
import { existsSync } from 'node:fs';
import { mkdir, stat, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Browser, BrowserPlatform, computeExecutablePath, getDownloadUrl, install } from '@puppeteer/browsers';
import { PINNED_BROWSER_VERSION, sha256File } from '../lib/preflight.mjs';

// SHA-256 of chrome-headless-shell.exe 159.0.8154.59 win64, recorded in F0
// (skills/clipforge-animation-benchmarks/references/render-results.md).
export const PINNED_EXECUTABLE_SHA256 = '27323491c002802d135d847f02f240c1b6f666aa12a0067f6631ff4e7787adc4';

export function defaultCacheDir() {
  return process.env.CLIPFORGE_HEADLESS_SHELL_DIR ?? path.join(os.homedir(), '.cache', 'clipforge', 'chrome-headless-shell');
}

function parse(argv) {
  const options = { cacheDir: defaultCacheDir(), check: false };
  for (let index = 0; index < argv.length; index++) {
    if (argv[index] === '--cache-dir') options.cacheDir = argv[++index];
    else if (argv[index] === '--check') options.check = true;
    else throw new Error('Argumento desconhecido: ' + argv[index]);
  }
  return options;
}

async function main(argv) {
  if (process.platform !== 'win32') throw new Error('O motor de animação fixa o chrome-headless-shell win64; outra plataforma pede outra verificação de hash.');
  const { cacheDir, check } = parse(argv);
  const options = { browser: Browser.CHROMEHEADLESSSHELL, buildId: PINNED_BROWSER_VERSION, platform: BrowserPlatform.WIN64, cacheDir };
  const executablePath = computeExecutablePath(options);
  const report = status => ({ status, executablePath, version: PINNED_BROWSER_VERSION, sha256: PINNED_EXECUTABLE_SHA256 });
  if (existsSync(executablePath)) {
    const actual = await sha256File(executablePath);
    if (actual !== PINNED_EXECUTABLE_SHA256) {
      throw new Error('chrome-headless-shell em ' + executablePath + ' tem SHA-256 ' + actual + ', esperado ' + PINNED_EXECUTABLE_SHA256 + '. Apague a pasta ' + path.dirname(path.dirname(executablePath)) + ' e rode o setup de novo.');
    }
    return report('present');
  }
  if (check) {
    process.exitCode = 1;
    return report('missing');
  }
  await mkdir(cacheDir, { recursive: true });
  await install({ ...options, unpack: true });
  const actual = await sha256File(executablePath);
  if (actual !== PINNED_EXECUTABLE_SHA256) {
    throw new Error('O chrome-headless-shell baixado tem SHA-256 ' + actual + ', esperado ' + PINNED_EXECUTABLE_SHA256 + '. Nada foi usado; apague ' + path.dirname(path.dirname(executablePath)) + ' antes de tentar de novo.');
  }
  const record = {
    browser: 'chrome-headless-shell', buildId: PINNED_BROWSER_VERSION, platform: 'win64',
    url: getDownloadUrl(options.browser, options.platform, options.buildId).toString(),
    installedAt: new Date().toISOString(),
    executable: { path: executablePath, bytes: (await stat(executablePath)).size, sha256: actual },
  };
  await writeFile(path.join(cacheDir, 'browser.json'), JSON.stringify(record, null, 2) + '\n');
  return report('installed');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2))
    .then(result => console.log(JSON.stringify(result)))
    .catch(error => { console.error(error.message); process.exitCode = 1; });
}
