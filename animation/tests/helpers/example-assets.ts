// PLACEHOLDER B-roll of the F5 examples (examples/assets/assets.json): ids, kinds and files, shared by the
// golden harness and the example tests. The images are committed; the video is built by
// examples/assets/make-placeholders.mjs into a temp folder (mp4 is git-ignored).
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { packageRoot } from './fixtures.ts';

export interface ExampleAsset {
  assetId: string;
  kind: 'image' | 'video' | 'lottie';
  /** File name inside examples/assets (images and Lottie) or in the folder given to `buildExampleVideo`. */
  file: string;
}

const ASSETS_DIR = join(packageRoot, 'examples', 'assets');

export function exampleAssets(): ExampleAsset[] {
  return JSON.parse(readFileSync(join(ASSETS_DIR, 'assets.json'), 'utf8')).assets as ExampleAsset[];
}

/** Assets as the validation context wants them (id and kind). */
export function exampleAssetContext(): { assetId: string; kind: string }[] {
  return exampleAssets().map((asset) => ({ assetId: asset.assetId, kind: asset.kind }));
}

/** Absolute path of a committed asset of the examples (every kind but the video). */
export function exampleImagePath(asset: ExampleAsset): string {
  return join(ASSETS_DIR, asset.file);
}

/** Generates the placeholder video with FFmpeg into `dir`; returns its path, or null when FFmpeg is missing. */
export function buildExampleVideo(dir: string): string | null {
  const video = join(dir, 'placeholder-video.mp4');
  try {
    execFileSync(process.execPath, [join(ASSETS_DIR, 'make-placeholders.mjs'), '--video', dir], { stdio: 'ignore' });
  } catch {
    return null;
  }
  return existsSync(video) ? video : null;
}
