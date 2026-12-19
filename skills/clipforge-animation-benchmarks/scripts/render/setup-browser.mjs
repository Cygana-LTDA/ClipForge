// Installs the pinned chrome-headless-shell for the F0 render benchmarks.
//
//   node setup-browser.mjs            (dry-run: prints the plan, downloads nothing)
//   node setup-browser.mjs --apply    (downloads once, records hashes in browser.json)
//
// The browser lives outside OneDrive (sync would churn on ~200 MB of DLLs) and is
// never committed: Google's redistribution terms for the binary are unclear
// (docs/index.html#animacao-renderer). The archive is kept until its SHA-256 is recorded,
// then @puppeteer/browsers unpacks it from the same file, so the hash describes
// exactly what was unpacked.
import { createHash } from 'node:crypto';
import { createReadStream, existsSync } from 'node:fs';
import { mkdir, readFile, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import {
  Browser, BrowserPlatform, computeExecutablePath, getDownloadUrl, install,
} from '@puppeteer/browsers';
import { BROWSER_BUILD_ID, BROWSER_CACHE_DIR, browserManifestPath } from './lib/config.mjs';

async function sha256(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

async function main(args) {
  const apply = args.includes('--apply');
  const options = { browser: Browser.CHROMEHEADLESSSHELL, buildId: BROWSER_BUILD_ID, platform: BrowserPlatform.WIN64, cacheDir: BROWSER_CACHE_DIR };
  const url = getDownloadUrl(options.browser, options.platform, options.buildId).toString();
  const executable = computeExecutablePath(options);
  const manifest = browserManifestPath();
  if (!apply) {
    console.log(JSON.stringify({ mode: 'dry-run', url, cacheDir: BROWSER_CACHE_DIR, executable, installed: existsSync(executable), manifest }, null, 2));
    return;
  }
  if (existsSync(executable) && existsSync(manifest)) {
    console.log(await readFile(manifest, 'utf8'));
    return;
  }
  await mkdir(BROWSER_CACHE_DIR, { recursive: true });
  const archive = await install({ ...options, unpack: false });
  const archiveInfo = { path: archive, bytes: (await stat(archive)).size, sha256: await sha256(archive) };
  await install({ ...options, unpack: true });
  const record = {
    browser: 'chrome-headless-shell', buildId: BROWSER_BUILD_ID, platform: 'win64', url,
    installedAt: new Date().toISOString(),
    archive: { file: path.basename(archive.toString()), bytes: archiveInfo.bytes, sha256: archiveInfo.sha256 },
    executable: { path: executable, bytes: (await stat(executable)).size, sha256: await sha256(executable) },
  };
  await writeFile(manifest, JSON.stringify(record, null, 2) + '\n');
  console.log(JSON.stringify(record, null, 2));
}

main(process.argv.slice(2)).catch(error => { console.error(error.stack ?? error.message); process.exitCode = 1; });
