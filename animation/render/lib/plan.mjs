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

export const DEFAULT_CHUNK_FRAMES = 300;
export const DEFAULT_MAX_WORKERS = 5;
// Upper bounds the renderer accepts from the API. The API's formula uses 300
// frames and min(5, chunks) workers (F0 decision); other values are accepted
// when they follow the same geometry, so another machine can be tuned without a
// contract change.
export const MAX_WORKERS = 16;
export const MAX_CHUNK_FRAMES = 5400;

// `endFrame` is the exclusive end (durationFrames for a whole document).
export function expectedPlan(endFrame, { chunkFrames = DEFAULT_CHUNK_FRAMES, maxWorkers = DEFAULT_MAX_WORKERS, startFrame = 0 } = {}) {
  const count = Math.ceil((endFrame - startFrame) / chunkFrames);
  const workers = Math.min(maxWorkers, count);
  const chunks = [];
  for (let index = 0; index < count; index++) {
    chunks.push({
      index,
      startFrame: startFrame + index * chunkFrames,
      endFrame: Math.min(startFrame + (index + 1) * chunkFrames, endFrame),
      worker: index % workers,
    });
  }
  return { workers, chunkFrames, chunks };
}

// Issues for a video plan ({workers, chunkFrames, chunks}); [] when valid.
// `at` is the JSON path prefix used in messages.
// `startFrame` shifts the expected chunks for the overlay range (0 otherwise).
export function videoPlanIssues(plan, durationFrames, at = '$.plan', startFrame = 0) {
  const issues = [];
  const { workers, chunkFrames, chunks } = plan;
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
  const expected = expectedPlan(durationFrames, { chunkFrames, maxWorkers: workers, startFrame });
  if (chunks.length !== expected.chunks.length) {
    issues.push({ path: at + '.chunks', message: 'esperados ' + expected.chunks.length + ' chunks de ' + chunkFrames + ' quadros para durationFrames ' + durationFrames + '; recebidos ' + chunks.length });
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
