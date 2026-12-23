// The picture of one layer or scene, asked to the page of the real runtime (scripts/preview.ts).
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { packageRoot, type PreparedExample } from './example-input.ts';

export interface Shot {
  key: string;
  scene: string;
  layer?: string;
  /** Frames of the document to choose from. */
  frames: number[];
}

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

const FRAME = { width: 1080, height: 1920 };
/** The comparison is made at this part of the size: enough to find an element, and sixteen times fewer pixels. */
const PROBE = 0.25;
/** Side of the longest edge of the picture. */
const LONGEST = 960;
/** A cut smaller than this would be blown up until it no longer looks like the video. */
const SMALLEST = 300;

type Picture = { width: number; height: number; channels: number; data: Uint8Array };

/** Where two pictures differ, in pixels of the frame, and how many points do. */
export function difference(a: Picture, b: Picture, scale = PROBE): { box: Box | null; points: number } {
  let [left, top, right, bottom, points] = [a.width, a.height, -1, -1, 0];
  for (let y = 0; y < a.height; y++) {
    for (let x = 0; x < a.width; x++) {
      const [i, j] = [(y * a.width + x) * a.channels, (y * b.width + x) * b.channels];
      if (Math.abs(a.data[i] - b.data[j]) + Math.abs(a.data[i + 1] - b.data[j + 1]) + Math.abs(a.data[i + 2] - b.data[j + 2]) <= 12) continue;
      points++;
      [left, top, right, bottom] = [Math.min(left, x), Math.min(top, y), Math.max(right, x), Math.max(bottom, y)];
    }
  }
  return { points, box: points === 0 ? null : { left: left / scale, top: top / scale, right: (right + 1) / scale, bottom: (bottom + 1) / scale } };
}

/** The part of the frame to show: the element with some room around it, or everything when it takes most of the frame. */
export function cut({ left, top, right, bottom }: Box): { x: number; y: number; width: number; height: number } {
  if ((right - left) * (bottom - top) > 0.6 * FRAME.width * FRAME.height) return { x: 0, y: 0, ...FRAME };
  const room = 0.08 * Math.max(right - left, bottom - top) + 24;
  // A long line would be a strip on the screen: it keeps at least a third of its longer side.
  const width = Math.min(FRAME.width, Math.max(right - left + 2 * room, (bottom - top) / 3, SMALLEST));
  const height = Math.min(FRAME.height, Math.max(bottom - top + 2 * room, width / 3, SMALLEST));
  const within = (centre: number, size: number, limit: number) => Math.round(Math.min(Math.max(0, centre - size / 2), limit - size));
  return { x: within((left + right) / 2, width, FRAME.width), y: within((top + bottom) / 2, height, FRAME.height), width: Math.round(width), height: Math.round(height) };
}

/** Leaves on screen only the layer and the grounds, or takes the layer (or the whole scene) away. */
const show = (scene: string, layer: string | undefined, grounds: readonly string[], shown: boolean) => `(() => {
  const scene = document.querySelector('[data-cf-scene="${scene}"]');
  if (!scene) return false;
  const kept = ${JSON.stringify([...grounds, ...(layer ? [layer] : [])])};
  const at = ${layer ? `scene.querySelector('[data-cf-layer="${layer}"]')` : 'scene'};
  if (!at) return false;
  for (const other of scene.querySelectorAll('[data-cf-layer]')) {
    if (${layer ? 'true' : 'false'} && !other.contains(at) && !at.contains(other)) other.style.display = kept.includes(other.dataset.cfLayer) ? '' : 'none';
  }
  at.style.visibility = ${shown ? "''" : "'hidden'"};
  at.style.opacity = ${shown ? "''" : "'0'"};
  return true;
})()`;

const load = (file: string) => import(pathToFileURL(join(packageRoot, 'render', 'lib', file)).href);
const GROUNDS = ['texture.brand-ground', 'basic.solid'];

export async function* drawPictures({ base, workDir, composition }: PreparedExample, shots: readonly Shot[]): AsyncGenerator<{ key: string; picture?: Buffer; why?: string }> {
  const [{ openRuntimePage, startBrowsers }, { evaluate, seekFrame }, { Cleanup }, { Protocol }, { withLottieData }, { withVideoFrames }, { decodePng }] = await Promise.all(
    ['render.mjs', 'browser.mjs', 'lifecycle.mjs', 'protocol.mjs', 'lottie.mjs', 'video-frames.mjs', 'png.mjs'].map(load),
  );
  const cleanup = new Cleanup();
  const privateDir = join(workDir, 'previa');
  try {
    let input: any = {
      ...base,
      profile: 'lint',
      capture: { method: 'captureScreenshot', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
      plan: { workers: 1, chunkFrames: null, chunks: [] },
      frames: [...new Set(shots.flatMap(({ frames }) => frames))].sort((a, b) => a - b),
    };
    input = await withVideoFrames(await withLottieData(input), { dir: join(privateDir, 'video'), cleanup });
    const started = await startBrowsers(input, { privateDir }, 1, { cleanup, protocol: new Protocol(() => {}), ctx: { aborted: null }, forceFallback: true });
    for (const { key, scene, layer, frames } of shots) {
      // A page of its own: what one shot hides must not be missing from the next.
      const { page, session } = await openRuntimePage(input, started.browsers[0], started.method, {});
      const photo = async (clip: Record<string, number>, options: Record<string, unknown>) =>
        Buffer.from((await session.send('Page.captureScreenshot', { ...options, clip, fromSurface: true, captureBeyondViewport: false })).data, 'base64');
      const probe = async () => decodePng(await photo({ x: 0, y: 0, ...FRAME, scale: PROBE }, { format: 'png' })) as Picture;
      const own = composition.scenes.find(({ id }) => id === scene)!;
      const grounds = 'layers' in own && own.layers ? own.layers.filter(({ element }) => GROUNDS.includes(element.id)).map(({ id }) => id) : [];
      const seen: { frame: number; box: Box; points: number }[] = [];
      for (const frame of frames) {
        await seekFrame(session, frame, { beginFrame: false, where: { frame } });
        if (!(await evaluate(session, show(scene, layer, grounds, true)))) continue;
        const withIt = await probe();
        await evaluate(session, show(scene, layer, grounds, false));
        const { box, points } = difference(withIt, await probe());
        await evaluate(session, show(scene, layer, grounds, true));
        if (box) seen.push({ frame, box, points });
      }
      // The last moment shows a build-up whole. An earlier one wins only when the item is already leaving by then.
      const most = Math.max(...seen.map(({ points }) => points));
      const best = seen.filter(({ points }) => points >= 0.4 * most).pop();
      if (!best) yield { key, why: 'o exemplo não mostra nada deste item nos quadros olhados' };
      else {
        await seekFrame(session, best.frame, { beginFrame: false, where: { frame: best.frame } });
        await evaluate(session, show(scene, layer, grounds, true));
        const part = cut(best.box);
        yield { key, picture: await photo({ ...part, scale: Math.min(1, LONGEST / Math.max(part.width, part.height)) }, { format: 'jpeg', quality: 86 }) };
      }
      await page.close().catch(() => {});
    }
  } finally {
    await cleanup.run();
  }
}
