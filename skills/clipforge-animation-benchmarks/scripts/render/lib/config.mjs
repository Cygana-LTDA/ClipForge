// Fixed locations and versions for the F0 render benchmarks.
import { existsSync, statSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Pinned build. Chrome for Testing "stable" resolved to 159.0.8154.59 on
// 2026-12-10, which is also the revision puppeteer-core 26.1.0 is tested with.
// Changing it invalidates every number in references/render-results.md.
export const BROWSER_BUILD_ID = '159.0.8154.59';

const CACHE_ROOT = path.join(os.homedir(), '.cache', 'clipforge');
export const BROWSER_CACHE_DIR = process.env.CLIPFORGE_HEADLESS_SHELL_DIR ?? path.join(CACHE_ROOT, 'chrome-headless-shell');
// Shared with the voice half of F0: only one GPU-heavy measurement at a time.
export const HEAVY_LOCK_PATH = process.env.CLIPFORGE_F0_LOCK ?? path.join(CACHE_ROOT, 'animation-f0', 'heavy-measure.lock');

export const SCRIPT_DIR = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
export const SCENES_DIR = path.join(SCRIPT_DIR, 'scenes');

export function browserManifestPath() {
  return path.join(BROWSER_CACHE_DIR, 'browser.json');
}

// The main checkout owns artifacts/ (git-ignored). A worktree has a `.git` file,
// the main checkout a `.git` directory, so walk up to the directory.
export function mainCheckoutRoot(start = SCRIPT_DIR) {
  let dir = start;
  for (;;) {
    const marker = path.join(dir, '.git');
    if (existsSync(marker) && statSync(marker).isDirectory()) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) throw new Error('Repositório do ClipForge não encontrado acima de ' + start);
    dir = parent;
  }
}

export function artifactsDir() {
  return process.env.CLIPFORGE_F0_RENDER_OUT ?? path.join(mainCheckoutRoot(), 'artifacts', 'animation-f0', 'render');
}
