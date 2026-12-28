// Lint profile (docs/index.html#animacao-lint): measures the composition in
// the browser and writes the layout lint issues, without encoding anything.
//
// Two passes, one after the other, each with up to LINT_WORKERS browsers. Nearly all the time of a lint is a browser
// waiting for the GPU to hand back a capture, with the CPU idle, so several of them wait together (docs/index.html#animacao-lint-fila):
//   1. layout, device scale 1 (the size of the composition): for each sampled frame
//      (input.frames, chosen by the API: scene start/middle/end, layer edges
//      and every 10th frame), seek, measure texts and strokes through
//      window.__clipforgeLint, hide the glyphs and capture a PNG of what is
//      behind them for the contrast rule.
//   2. motion, device scale 0.25 (270 × 480, or 480 × 270 in the horizontal): every frame in order, PNG,
//      reduced to 10 × 10 luminance blocks for the flash, static-segment and
//      first-frame rules. Flashes and stills need consecutive frames; a
//      quarter-size capture keeps that affordable (a 25 s piece is 750
//      captures) and the 40-px blocks it yields are far below the 10° field.
//
// What a rule reads in one frame alone is read as soon as it is captured; the analyzers, which compare frames, receive
// it in frame order (inOrder). The plan is a function of the number of frames only, never of the machine, so a lint
// repeated anywhere captures each frame with the same history (#animacao-determinismo).
//
// The analyzers are the TypeScript modules of animation/src/lint, imported
// directly (Node strips the types): the unit tests of the package and this
// renderer run the same code. They are loaded only here, so the video
// profiles do not depend on TypeScript support in Node.
import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { assertPageHealthy, captureFrame, evaluate, seekFrame } from './browser.mjs';
import { RenderError } from './errors.mjs';
import { captureSize, formatOf } from './format.mjs';
import { decodePng } from './png.mjs';
import { chunksForWorker } from './plan.mjs';
import { ProgressCounter } from './protocol.mjs';
import { captureSettings, environmentOf, openRuntimePage, startBrowsers, startWatchdog, writeFrameHashes } from './render.mjs';

// Fixed by the contract: the API's cache of lint results depends on it.
export const MOTION_DEVICE_SCALE = 0.25;

// Browsers of each pass. The memory they take is in the `animation-lint` row of scheduler/job-resources.json: measure it
// again when this changes.
export const LINT_WORKERS = 4;
// Frames of a chunk. Fewer than the first are not worth a browser, and the last bounds what waits for its turn in memory.
const LAYOUT_CHUNK = { min: 20, max: 150 };
const MOTION_CHUNK = { min: 100, max: 600 };

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

const HOOKS_EXPRESSION = `(() => {
  const hooks = window.__clipforgeLint;
  return hooks && typeof hooks.measure === 'function' && typeof hooks.setTextHidden === 'function' ? hooks.version : null;
})()`;

async function loadAnalyzers() {
  try {
    const wide = await import('../../src/lint/wide-screen.ts');
    const pattern = await import('../../src/lint/pattern.ts');
    const mixed = await import('../../src/lint/transition-texts.ts');
    const gradient = await import('../../src/lint/dark-gradient.ts');
    const [analyze, math, motion, templates, lottie, transition, objects, tone, place, passage, wobble, light] = await Promise.all([
      import('../../src/lint/analyze.ts'), import('../../src/lint/math.ts'), import('../../src/lint/motion.ts'),
      // Static template checks (F5): computed from the composition alone, no capture (src/templates/static-checks.ts).
      import('../../src/templates/static-checks.ts'),
      import('../../src/lint/lottie-text.ts'),
      import('../../src/lint/transition.ts'),
      import('../../src/lint/caption-objects.ts'), import('../../src/lint/caption-tone.ts'),
      import('../../src/lint/horizontal-place.ts'),
      import('../../src/lint/passage.ts'), import('../../src/lint/text-wobble.ts'), import('../../src/lint/light.ts'),
    ]);
    return { ...wide, ...pattern, ...mixed, ...gradient, ...analyze, withQuads: math.withQuads, withStrokeQuad: math.withStrokeQuad, lintRuler: math.lintRuler, ...motion, templateStaticIssues: templates.templateStaticIssues, lottieTextIssues: lottie.lottieTextIssues, transitionIssues: transition.transitionIssues,
      CaptionObjectsLint: objects.CaptionObjectsLint, captionToneIssues: tone.captionToneIssues, horizontalPlace: place.horizontalPlace, layerMotion: passage.layerMotion, MovedTexts: passage.MovedTexts, TextWobbleLint: wobble.TextWobbleLint, LightLint: light.LightLint, lightSample: light.lightSample };
  } catch (error) {
    throw new RenderError('render.lint_unavailable', 'Não foi possível carregar animation/src/lint (o lint exige Node com suporte a TypeScript, 22.18 ou mais novo): ' + error.message);
  }
}

// The corners of what `expression` returns, [] when the browser cannot answer.
async function contentQuads(session, expression) {
  const { result: remote } = await session.send('Runtime.evaluate', { expression });
  if (!remote.objectId) return [];
  try {
    return (await session.send('DOM.getContentQuads', { objectId: remote.objectId })).quads;
  } catch {
    return [];
  } finally {
    await session.send('Runtime.releaseObject', { objectId: remote.objectId });
  }
}

// The page can only read the upright box around a rotated or projected line; the browser knows its four corners. Asked
// per text node and only for those texts. A node it cannot answer for leaves the text with the upright boxes.
export async function withTiltedQuads(session, texts, { withQuads }) {
  const result = [];
  for (const [index, text] of texts.entries()) {
    if (!text.tilted) { result.push(text); continue; }
    const quads = [];
    for (let node = 0; node < text.tilted.nodes; node++) {
      quads.push(await contentQuads(session, `window.__clipforgeLint.tiltedNode(${index}, ${node})`));
    }
    result.push(withQuads(text, quads));
  }
  return result;
}

// The same for borders and SVG strokes: one question per element, which many strokes of a drawing share.
export async function withStrokeQuads(session, strokes, { withStrokeQuad }) {
  const corners = new Map();
  for (const { tilted } of strokes) {
    if (!tilted || corners.has(tilted.element)) continue;
    corners.set(tilted.element, (await contentQuads(session, `window.__clipforgeLint.tiltedElement(${tilted.element})`))[0] ?? []);
  }
  return strokes.map(stroke => (stroke.tilted ? withStrokeQuad(stroke, corners.get(stroke.tilted.element)) : stroke));
}

function decode(bytes, at) {
  try {
    return decodePng(bytes);
  } catch (error) {
    throw new RenderError('render.capture_failed', 'Captura do lint ilegível: ' + error.message, at);
  }
}

// The input of the motion pass: same composition and browser, smaller device scale.
export function motionInput(input) {
  return { ...input, capture: { ...input.capture, deviceScaleFactor: MOTION_DEVICE_SCALE, ...captureSize(formatOf(input.composition), MOTION_DEVICE_SCALE) } };
}

// Positions [startFrame, endFrame) of a list of `count` frames and the worker that captures them: one stretch each while
// the list is short, chunks in turns when it is long.
export function lintPlan(count, { min, max }, workers = LINT_WORKERS) {
  const size = Math.min(max, Math.max(min, Math.ceil(count / workers)));
  const chunks = Array.from({ length: Math.ceil(count / size) }, (_, index) => ({ index, startFrame: index * size, endFrame: Math.min(count, (index + 1) * size), worker: index % workers }));
  return { workers: Math.min(workers, chunks.length), chunks };
}

// Hands to `take` what arrives out of order, by position: 0, 1, 2, …
export function inOrder(take) {
  const waiting = new Map();
  let next = 0;
  return (position, item) => {
    waiting.set(position, item);
    for (; waiting.has(next); next++) {
      const ready = waiting.get(next);
      waiting.delete(next);
      take(ready);
    }
  };
}

// `reduce` of the last capture, again, when the next one has the same bytes: a still stretch is decoded once.
function remember(reduce) {
  let last = null;
  return (bytes, at) => {
    if (!last?.bytes.equals(bytes)) last = { bytes, value: reduce(decode(bytes, at)) };
    return last.value;
  };
}

// Captures `frames` in the browsers of `started`. `visitor()` gives, for each page, the function that visits a frame and
// returns what the rules need of it; `take` receives that in frame order.
async function capturePass(input, started, plan, frames, { visitor, take, progress, ctx, abortWith, now }) {
  const activity = started.browsers.map(() => now());
  const stopWatchdog = startWatchdog(activity, abortWith);
  const arrive = inOrder(take);
  const runWorker = async worker => {
    for (const chunk of chunksForWorker(plan, worker)) {
      if (ctx.aborted) return;
      const { page, session, state } = await openRuntimePage(input, started.browsers[worker], started.method, { frame: frames[chunk.startFrame] });
      const visit = await visitor(session, state);
      activity[worker] = now();
      for (let position = chunk.startFrame; position < chunk.endFrame; position++) {
        if (ctx.aborted) return;
        const at = { frame: frames[position] };
        await seekFrame(session, at.frame, { beginFrame: started.method === 'beginFrame', where: at });
        arrive(position, await visit(at.frame, at));
        progress.add(1);
        activity[worker] = now();
      }
      await page.close().catch(() => {});
      activity[worker] = now();
    }
    activity[worker] = null; // done: the watchdog ignores it
  };
  try {
    await Promise.allSettled(started.browsers.map((_, worker) => runWorker(worker).catch(error => abortWith(error))));
  } finally {
    stopWatchdog();
  }
  if (ctx.aborted) throw ctx.aborted;
}

async function closeBrowsers(started, cleanup) {
  for (const browser of started.browsers) cleanup.forgetBrowser(browser);
  await Promise.all(started.browsers.map(browser => browser.close().catch(() => browser.process()?.kill('SIGKILL'))));
}

export async function renderLint(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, rendererVersion, startedAt, now }) {
  const analyzers = await loadAnalyzers();
  const composition = input.composition;
  const layoutFrames = input.frames;
  const durationFrames = composition.durationFrames;
  const ruler = analyzers.lintRuler(composition);
  const carried = analyzers.layerMotion(composition, analyzers.VISIBLE_ALPHA);
  const moved = new analyzers.MovedTexts(composition, analyzers.VISIBLE_ALPHA);
  const layout = new analyzers.LayoutLint(analyzers.horizontalPlace(composition), composition.destination,
    text => moved.motionOf(text) ?? carried(text), ruler);
  const captions = new analyzers.CaptionObjectsLint(ruler.frame);
  const wide = new analyzers.WideScreenLint(composition);
  const wobbling = new analyzers.TextWobbleLint(composition);
  const patterns = new analyzers.PatternLint(composition);
  const mixing = new analyzers.TransitionTextsLint(composition);
  const banding = new analyzers.DarkGradientLint(composition);
  const spans = composition.scenes.map(scene => ({ startFrame: scene.startFrame, endFrame: scene.endFrame }));
  const motion = new analyzers.MotionLint(composition.fps, spans);
  const light = new analyzers.LightLint(composition.fps, spans);
  const progress = new ProgressCounter(protocol, layoutFrames.length + durationFrames);
  const hashes = [];
  let environment = null;
  let captureMethod = null;
  await mkdir(job.privateDir, { recursive: true });

  try {
    // Pass 1: layout and contrast at full size.
    const settings = captureSettings(input);
    const layoutJob = { ...job, privateDir: path.join(job.privateDir, 'layout') };
    const layoutPlan = lintPlan(layoutFrames.length, LAYOUT_CHUNK);
    const started = await startBrowsers(input, layoutJob, layoutPlan.workers, { cleanup, protocol, ctx, forceFallback });
    captureMethod = started.method;
    environment = { ...environmentOf(input, { args: started.args, gpuRenderer: started.gpuRenderer, ffmpeg: null, rendererVersion }), motionDeviceScaleFactor: MOTION_DEVICE_SCALE };
    protocol.started({ profile: 'lint', captureMethod, encoder: null, environment });
    protocol.phase('capture');
    progress.flush();
    await capturePass(input, started, layoutPlan, layoutFrames, {
      progress, ctx, abortWith, now,
      visitor: async (session, state) => {
        if (await evaluate(session, HOOKS_EXPRESSION) !== 1) {
          throw new RenderError('render.runtime_error', 'O bundle do runtime não tem window.__clipforgeLint v1; rode npm run build em animation/.');
        }
        const pixels = remember(image => ({ image, gradient: analyzers.darkGradient(image) }));
        return async (frame, at) => {
          const measured = await evaluate(session, 'window.__clipforgeLint.measure()');
          const texts = await withTiltedQuads(session, measured.texts, analyzers);
          const strokes = await withStrokeQuads(session, measured.strokes, analyzers);
          await evaluate(session, 'window.__clipforgeLint.setTextHidden(true)');
          const bytes = await captureFrame(session, { method: captureMethod, ...settings, fast: true, where: at });
          await evaluate(session, 'window.__clipforgeLint.setTextHidden(false)');
          assertPageHealthy(state, at);
          const pictures = await evaluate(session, analyzers.PICTURES_EXPRESSION);
          const { image, gradient } = pixels(bytes, at);
          return { frame, texts, strokes, gradient, objects: measured.objects, copies: measured.copies, pictures, sha256: sha256(bytes), contrasts: layout.contrasts(texts, image) };
        };
      },
      take: ({ frame, texts, strokes, gradient, objects, copies, pictures, sha256: hash, contrasts }) => {
        hashes.push({ frame, sha256: hash });
        moved.expect(texts);
        layout.add({ frame, texts, strokes }, contrasts);
        wobbling.add(frame, texts);
        patterns.add(frame, copies);
        mixing.add(frame, texts);
        banding.add(frame, gradient);
        captions.add({ frame, texts, strokes, objects });
        wide.add(frame, texts, pictures);
      },
    });
    await closeBrowsers(started, cleanup);

    // Pass 2: every frame at quarter size for flashes, stills and the first frame.
    const small = motionInput(input);
    const motionSettings = captureSettings(small);
    const motionJob = { ...job, privateDir: path.join(job.privateDir, 'motion') };
    const motionPlan = lintPlan(durationFrames, MOTION_CHUNK);
    const second = await startBrowsers(small, motionJob, motionPlan.workers, { cleanup, protocol, ctx, forceFallback });
    if (second.method !== captureMethod) {
      protocol.warning('render.capture_fallback', 'A passada de movimento do lint usou ' + second.method + '; a de layout usou ' + captureMethod + '.');
    }
    await capturePass(small, second, motionPlan, Array.from({ length: durationFrames }, (_, frame) => frame), {
      progress, ctx, abortWith, now,
      visitor: async (session, state) => {
        const read = remember(image => ({ blocks: analyzers.blockLuminance(image), seen: analyzers.lightSample(image) }));
        return async (frame, at) => {
          // Every frame passes here, so this is where a text carried by its own element is followed (src/lint/passage.ts).
          const texts = moved.needs(frame) ? (await evaluate(session, 'window.__clipforgeLint.measure()')).texts : null;
          const bytes = await captureFrame(session, { method: second.method, ...motionSettings, fast: true, where: at });
          assertPageHealthy(state, at);
          return { frame, texts, ...read(bytes, at) };
        };
      },
      take: ({ frame, texts, blocks, seen }) => {
        if (texts) moved.add(frame, texts);
        motion.add(frame, blocks);
        light.add(frame, seen);
      },
    });
    await closeBrowsers(second, cleanup);
  } catch (error) {
    abortWith(error);
  }
  if (ctx.aborted) throw ctx.aborted;

  const issues = analyzers.sortIssues([...layout.issues(), ...motion.issues(layout.firstFrameHasText), ...light.issues(motion.flashFrames), ...analyzers.templateStaticIssues(composition),
    ...analyzers.lottieTextIssues(composition, input.assets), ...analyzers.transitionIssues(composition),
    ...wide.issues(),
    ...captions.issues(), ...wobbling.issues(), ...patterns.issues(), ...mixing.issues(), ...banding.issues(), ...analyzers.captionToneIssues(composition)]);
  const summary = { errors: issues.filter(issue => issue.severity === 'error').length, warnings: issues.filter(issue => issue.severity === 'warning').length };
  const flash = motion.flashWindow;
  const motionSize = captureSize(formatOf(composition), MOTION_DEVICE_SCALE);
  const document = {
    revisionId: input.revisionId,
    documentSha256: composition.documentSha256,
    profile: 'lint',
    environment,
    layoutFrames,
    motion: { frames: motion.frames, width: motionSize.outputWidth, height: motionSize.outputHeight, block: analyzers.MOTION_BLOCK, maxFlashesPerSecond: flash ? flash.flashes : 0 },
    summary,
    issues,
  };
  try {
    await writeFile(job.lintPath, JSON.stringify(document, null, 2) + '\n');
  } catch (error) {
    throw new RenderError('render.io_failed', 'Não foi possível gravar ' + job.lintPath + ': ' + error.code);
  }
  await writeFrameHashes(input, job, environment, hashes);
  cleanup.forgetPath(job.lintPath);
  cleanup.forgetPath(job.frameHashesPath);
  await cleanup.run(); // removes .renderer/
  return {
    status: 'completed',
    profile: 'lint',
    frames: layoutFrames.length + durationFrames,
    lintPath: job.lintPath,
    frameHashesPath: job.frameHashesPath,
    summary,
    encoder: null,
    captureMethod,
    elapsedMs: Math.round(now() - startedAt),
    environment,
  };
}
