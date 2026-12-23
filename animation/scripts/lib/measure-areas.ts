// Boxes of what a document draws in some frames, asked to the page of the real runtime through the hooks of the layout
// lint. Nothing is captured: it draws by software, with no GPU, no lock and no turn in the machine queue.
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import type { FrameMeasurement, Rect } from '../../src/lint/types.ts';
import { ExampleError } from './example-error.ts';
import { packageRoot, type PreparedExample } from './example-input.ts';
import type { MeasuredBox } from './moments.ts';

/**
 * The drawn part of each character. They are a canvas with empty room around them, so the box comes from the pixels;
 * every fourth one is enough to place a caption.
 */
const FIGURES = `[...document.querySelectorAll('canvas[data-cf-object]')].map((canvas) => {
  const { width, height } = canvas;
  if (!width || !height) return null;
  const { data } = canvas.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, width, height);
  let [left, top, right, bottom] = [width, height, -1, -1];
  for (let y = 0; y < height; y += 4) for (let x = 0; x < width; x += 4) if (data[(y * width + x) * 4 + 3] > 40) {
    left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y); bottom = Math.max(bottom, y);
  }
  if (right < 0) return null;
  const at = canvas.getBoundingClientRect();
  return { left: at.x + left, top: at.y + top, right: at.x + right + 1, bottom: at.y + bottom + 1 };
})`;

const load = (file: string) => import(pathToFileURL(join(packageRoot, 'render', 'lib', file)).href);

export async function measureAreas({ base, workDir }: PreparedExample, frames: readonly number[]): Promise<{ frame: number; boxes: MeasuredBox[] }[]> {
  const [{ openRuntimePage, startBrowsers }, { evaluate, seekFrame }, { Cleanup }, { Protocol }, { withLottieData }, { withVideoFrames }] = await Promise.all(
    ['render.mjs', 'browser.mjs', 'lifecycle.mjs', 'protocol.mjs', 'lottie.mjs', 'video-frames.mjs'].map(load),
  );
  const cleanup = new Cleanup();
  const privateDir = join(workDir, 'medida');
  try {
    let input: any = {
      ...base,
      profile: 'lint',
      capture: { method: 'captureScreenshot', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
      plan: { workers: 1, chunkFrames: null, chunks: [] },
      frames,
    };
    input = await withVideoFrames(await withLottieData(input), { dir: join(privateDir, 'video'), cleanup });
    const started = await startBrowsers(input, { privateDir }, 1, { cleanup, protocol: new Protocol(() => {}), ctx: { aborted: null }, forceFallback: true });
    const { session } = await openRuntimePage(input, started.browsers[0], started.method, {});
    const out: { frame: number; boxes: MeasuredBox[] }[] = [];
    for (const frame of frames) {
      await seekFrame(session, frame, { beginFrame: false, where: { frame } });
      const { texts, objects = [] } = (await evaluate(session, 'window.__clipforgeLint.measure()')) as FrameMeasurement;
      const figures = ((await evaluate(session, FIGURES)) as (Rect | null)[]).filter((figure) => figure !== null);
      const faces = objects.filter(({ name }) => name === 'rosto do personagem');
      out.push({
        frame,
        boxes: [
          ...texts.filter(({ opacity }) => opacity >= 0.1).flatMap(({ scene, layer, prop, role, lines }) =>
            lines.map((box) => ({ name: `${role === 'caption' ? 'legenda' : 'texto'} ${prop ?? ''}`.trim(), scene, layer, box }))),
          ...objects.filter(({ opacity }) => opacity >= 0.1).map(({ scene, layer, name, bounds }) => ({ name, scene, layer, box: bounds })),
          // One figure for each face, when the page has both: the figure takes the scene and the layer of the face inside it.
          ...figures.flatMap((box) => {
            const face = faces.find(({ bounds }) => bounds.left < box.right && bounds.right > box.left && bounds.top < box.bottom && bounds.bottom > box.top);
            return face ? [{ name: 'corpo do personagem', scene: face.scene, layer: face.layer, box }] : [];
          }),
        ],
      });
    }
    return out;
  } catch (error) {
    throw new ExampleError(`a medida falhou: ${(error as Error).message}`);
  } finally {
    await cleanup.run();
  }
}
