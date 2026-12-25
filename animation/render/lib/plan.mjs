// Static chunk plan (docs/index.html#animacao-render-input, "Plano";
// #animacao-determinismo).
//
// Chunk k covers [chunkFrames*k, min(chunkFrames*(k+1), durationFrames)) and
// runs on worker k mod workers. The overlay profile (render-input v3) uses the
// same geometry shifted to its range: [s + chunkFrames*k, min(s +
// chunkFrames*(k+1), e)), so every frame of a range is still a function of the
// range's plan alone. The plan is static on purpose: every frame's
// history (fresh page per chunk, frames visited in ascending order) is a
// function of the plan alone, which is what lets two renders of the same
// revision produce byte-identical captures. A dynamic work queue would break
// that guarantee.
//
// `cuts` (optional, absent when empty) are the frames where a new page must
// start: each scene in perspective after the first one of the piece. On the GPU
// a page that draws a second perspective scene does not repeat its captures.
// The chunks then follow the geometry above inside each part between cuts, with
// index and worker counted over the whole plan. Twin of AnimationRenderPlan in
// ClipForge.Core; fixtures/render-plan/cases.json runs on both.

export const DEFAULT_CHUNK_FRAMES = 300;
export const DEFAULT_MAX_WORKERS = 5;
// Upper bounds the renderer accepts from the API. The API's formula uses 300
// frames and min(5, chunks) workers (F0 decision); other values are accepted
// when they follow the same geometry, so another machine can be tuned without a
// contract change.
export const MAX_WORKERS = 16;
export const MAX_CHUNK_FRAMES = 5400;

// Cuts of the scenes a plan of [startFrame, endFrame) draws. `scenes` have
// { startFrame, endFrame, perspective }, in document order.
export function perspectiveCuts(scenes, endFrame, startFrame = 0) {
  const drawn = scenes.filter(scene => scene.perspective && scene.startFrame < endFrame && scene.endFrame > startFrame);
  return drawn.slice(1).map(scene => scene.startFrame);
}

// `endFrame` is the exclusive end (durationFrames for a whole document).
export function expectedPlan(endFrame, { chunkFrames = DEFAULT_CHUNK_FRAMES, maxWorkers = DEFAULT_MAX_WORKERS, startFrame = 0, cuts = [] } = {}) {
  const ranges = [];
  const bounds = [startFrame, ...cuts, endFrame];
  for (let part = 0; part + 1 < bounds.length; part++) {
    for (let start = bounds[part]; start < bounds[part + 1]; start += chunkFrames) ranges.push([start, Math.min(start + chunkFrames, bounds[part + 1])]);
  }
  const workers = Math.min(maxWorkers, ranges.length);
  const chunks = ranges.map(([start, end], index) => ({ index, startFrame: start, endFrame: end, worker: index % workers }));
  return { workers, chunkFrames, ...(cuts.length > 0 ? { cuts } : {}), chunks };
}

// `cuts` out of order, outside the range or away from a scene start.
function cutIssues(cuts, startFrame, endFrame, sceneStarts, at) {
  if (!Array.isArray(cuts) || cuts.length === 0) return [{ path: at, message: 'precisa ser lista não vazia; sem corte, omita o campo' }];
  const issues = [];
  cuts.forEach((cut, position) => {
    const after = position === 0 ? startFrame : cuts[position - 1];
    if (!Number.isInteger(cut) || !(cut > after) || cut >= endFrame) issues.push({ path: at + '[' + position + ']', message: 'precisa ser inteiro maior que ' + after + ' e menor que ' + endFrame + ', em ordem crescente' });
    else if (sceneStarts && !sceneStarts.includes(cut)) issues.push({ path: at + '[' + position + ']', message: 'precisa ser o quadro inicial de uma cena; recebido ' + cut });
  });
  return issues;
}

// Issues for a video plan ({workers, chunkFrames, cuts?, chunks}); [] when valid.
// `at` is the JSON path prefix used in messages.
// `startFrame` shifts the expected chunks for the overlay range (0 otherwise).
// `sceneStarts` are the frames a cut may use.
export function videoPlanIssues(plan, durationFrames, at = '$.plan', startFrame = 0, sceneStarts = null) {
  const issues = [];
  const { workers, chunkFrames, chunks, cuts = [] } = plan;
  if (!Number.isInteger(chunkFrames) || chunkFrames < 1 || chunkFrames > MAX_CHUNK_FRAMES) {
    issues.push({ path: at + '.chunkFrames', message: 'precisa ser inteiro de 1 a ' + MAX_CHUNK_FRAMES + ' (a API usa ' + DEFAULT_CHUNK_FRAMES + ')' });
    return issues;
  }
  if (!Array.isArray(chunks) || chunks.length === 0) {
    issues.push({ path: at + '.chunks', message: 'precisa ser lista não vazia nos perfis draft, delivery e overlay' });
    return issues;
  }
  if (!Number.isInteger(workers) || workers < 1 || workers > Math.min(MAX_WORKERS, chunks.length)) {
    issues.push({ path: at + '.workers', message: 'precisa ser inteiro de 1 a min(' + MAX_WORKERS + ', número de chunks = ' + chunks.length + ')' });
    return issues;
  }
  if ('cuts' in plan) {
    issues.push(...cutIssues(cuts, startFrame, durationFrames, sceneStarts, at + '.cuts'));
    if (issues.length > 0) return issues;
  }
  const expected = expectedPlan(durationFrames, { chunkFrames, maxWorkers: workers, startFrame, cuts });
  if (chunks.length !== expected.chunks.length) {
    issues.push({ path: at + '.chunks', message: 'esperados ' + expected.chunks.length + ' chunks de ' + chunkFrames + ' quadros até o quadro ' + durationFrames + '; recebidos ' + chunks.length });
    return issues;
  }
  chunks.forEach((chunk, position) => {
    const want = expected.chunks[position];
    const where = at + '.chunks[' + position + ']';
    if (chunk === null || typeof chunk !== 'object' || Array.isArray(chunk)) {
      issues.push({ path: where, message: 'precisa ser objeto { index, startFrame, endFrame, worker }' });
      return;
    }
    for (const key of Object.keys(chunk)) {
      if (!['index', 'startFrame', 'endFrame', 'worker'].includes(key)) issues.push({ path: where + '.' + key, message: 'propriedade desconhecida' });
    }
    for (const key of ['index', 'startFrame', 'endFrame', 'worker']) {
      if (chunk[key] !== want[key]) {
        issues.push({ path: where + '.' + key, message: 'esperado ' + want[key] + ' (chunk k = [início + chunkFrames·k, min(início + chunkFrames·(k+1), fim)), worker = k mod workers); recebido ' + JSON.stringify(chunk[key]) });
      }
    }
  });
  return issues;
}

// Chunks of one worker in ascending order (the order it must render them).
export function chunksForWorker(plan, worker) {
  return plan.chunks.filter(chunk => chunk.worker === worker).sort((a, b) => a.index - b.index);
}

export function chunkFileName(index) {
  return 'chunk-' + String(index).padStart(4, '0') + '.mp4';
}

// The receipt of a chunk kept for a resumed render (lib/resume.mjs).
export function receiptFileName(index) {
  return 'chunk-' + String(index).padStart(4, '0') + '.json';
}

// Limit of a step that takes longer in a longer video: `verticalMs`, as always, up to the 5 400 frames of a vertical
// document, and the same time per frame above it. Twin of AnimationRendering.LongLimit.
export function longLimitMs(verticalMs, frames) {
  return Math.ceil(verticalMs * Math.max(1, frames / 5400));
}
