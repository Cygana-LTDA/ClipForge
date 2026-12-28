// Video assets as pre-extracted frames (F5, `media.video` and the video B-roll of the templates).
//
// The runtime never decodes video in Chromium (docs/index.html#animacao-principios): before the first seek the renderer
// extracts, with FFmpeg, exactly the 30 fps frames the composition can show and hands the runtime a URL template per
// video asset (`boot.assets[id].frames`, src/runtime/contract.ts BootVideoFrames). The element then only shows the
// image of the current frame, so the capture of a frame never depends on a decoder's state or on timing.
//
// THE RANGE RULE (docs/index.html#animacao-runtime, "Vídeo como quadros extraídos"). Its pure part is implemented
// twice, here and in ClipForge.Core/Animation/AnimationVideoFrames.cs, and both are tested against the shared
// fixtures in animation/fixtures/video-frames/: change one, change the other and the fixtures together.
//   - Usages. Layer scenes: every layer of element `media.video` (any version) with `asset`, `startSeconds`, `loop`
//     from its resolved props and length L = min(layer.endFrame, scene.durationFrames) − layer.startFrame. Template
//     scenes: every object node of the resolved props (recursive, lists included) with a string `asset` whose kind
//     is `video`, `startSeconds` (0 if absent), `loop` (true if absent) and L = scene.durationFrames. CONVENTION a
//     template must follow (or update in both implementations): it plays such a B-roll from the scene's frame 0 at
//     real speed (templates/shared/Backdrop.tsx). Only assets of kind `video` count.
//   - wanted(k) = round(startSeconds · 30) + k, k ∈ [0, L) (Math.round; C# rounds half away from zero, values ≥ 0).
//     This is the index pickVideoFrame (src/elements/media/motion.ts) asks for at layer/scene frame k.
//   - Frame files keep the ABSOLUTE source index (f-%06d.jpg, index i = the video at i/30 s), so pickVideoFrame is
//     unchanged. Phase 1 extracts each merged range [s, s+L). When a range comes up short (0 < produced < length),
//     the video has exactly N = s + produced frames at 30 fps; phase 2, only then, extracts the indexes still missing
//     for loop wrap (wanted mod N) and hold (N − 1, loop off). `count` is N when known, otherwise the largest
//     s + produced (a lower bound no usage reaches, so loop and hold never trigger). A range that produced nothing
//     while no range of the composition reveals N is an error (startSeconds after the end of the video); with a
//     cache that already knows N, a range at or past N without any range crossing N is the same error.
//   - A window may show only what comes after the end of a video that began well: the usage keeps in `first` the index
//     it plays from, and the end is looked for backwards from the range, never before `first` (END_SEARCH_FRAMES).
//   - At most maxExtractedFrames(format) frames are planned per render: 2 × the document limit of the format.
//   - Windows (profileWindows): a profile that draws part of the composition (overlay, frame) counts only the usages
//     visible in its frames plus frame 0, which the runtime mounts and settles in `ready` before any seek, and the
//     last frame of a scene held by the transition of the next one (withHeldFrames).
//
// Everything is written inside `dir` (the caller passes workDir/.renderer/video-frames, which the API deletes with
// workDir and Cleanup deletes on failure). FFmpeg output is untrusted: only the exit code, a bounded stderr tail
// and the names of the files it produced (matched against a fixed pattern) are used.
import { mkdir, readdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { RenderError, untrustedTail } from './errors.mjs';
import { HORIZONTAL, nearestFormat, VERTICAL } from './format.mjs';
import { runProcess } from './encode.mjs';
import { longLimitMs } from './plan.mjs';

/** Extraction rate: the composition's frame rate (document v1/v2 are always 30 fps). */
export const VIDEO_FRAME_FPS = 30;
/** Upper bound of planned extracted frames per render of a vertical document (2 × AnimationComposition.MaxDurationFrames). */
export const MAX_EXTRACTED_FRAMES = 10_800;
/** The same for a horizontal document: 2 × its 36 000 frames. */
export const MAX_EXTRACTED_FRAMES_HORIZONTAL = 72_000;

/** Twin of AnimationVideoFrames.MaxExtractedFramesOf; both limits are in the fixtures. */
export function maxExtractedFrames(format) {
  return format === HORIZONTAL ? MAX_EXTRACTED_FRAMES_HORIZONTAL : MAX_EXTRACTED_FRAMES;
}

/** The layer element whose `asset` is a video played from the layer's first frame. */
export const VIDEO_ELEMENT_ID = 'media.video';
const FILE_PATTERN = /^f-(\d{6})\.jpg$/;
/** The largest index the six-digit file name can hold. */
const MAX_INDEX = 999_999;

/**
 * A failure of the range rule. `code` is neutral (the fixtures use it): `frames_limit`, `start_after_end` or
 * `frames_missing`; the renderer maps it to a render.* code (withVideoFrames), the API to its own.
 */
export class VideoFramesError extends Error {
  constructor(code, message, assetId = null) {
    super(message);
    this.name = 'VideoFramesError';
    this.code = code;
    this.assetId = assetId;
  }
}

/**
 * How far back the first search for the end of a video goes; each next one goes twice as far. So a window on frame 600
 * of a 4 s video that repeats extracts a part of the video, and not the 600 frames before it.
 */
const END_SEARCH_FRAMES = 60;

/** First wanted index of a usage: round(startSeconds · 30), as pickVideoFrame computes it. */
export function videoStartIndex(startSeconds) {
  return Math.round(startSeconds * VIDEO_FRAME_FPS);
}

const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function kindOf(kinds, assetId) {
  const key = assetId.toLowerCase();
  return kinds instanceof Map ? kinds.get(key) : kinds[key];
}

function usageOf(props, assetId) {
  return {
    assetId: assetId.toLowerCase(),
    start: videoStartIndex(typeof props.startSeconds === 'number' ? props.startSeconds : 0),
    loop: typeof props.loop === 'boolean' ? props.loop : true,
  };
}

/**
 * `windows` plus the frames they draw without containing them: while a scene enters with a transition, the previous
 * one is on screen, stopped on its last frame. Twin of AnimationVideoFrames.WithHeldFrames.
 */
function withHeldFrames(composition, windows) {
  const held = composition.scenes
    .filter(({ startFrame, transition }) => windows.some(([from, to]) => from < startFrame + (transition?.durationFrames ?? 0) && to > startFrame))
    .map(({ startFrame }) => [startFrame - 1, startFrame]);
  return mergeIntervals([...windows, ...held]);
}

/**
 * The video usages of a resolved composition (see the header). `kinds` maps lowercase asset ids to their kind
 * (Map or plain object). `windows`, when given, is a list of absolute composition frame ranges [start, end): only
 * the part of each usage visible in them counts (the overlay range, the frames of a frame request).
 * Returns `{ assetId, start, length, loop }` with lowercase ids, in document order. A usage cut at its beginning by a
 * window also has `first`, the index of the frame it plays from.
 */
export function videoUsages(composition, kinds, windows = null) {
  if (windows) windows = withHeldFrames(composition, windows);
  const usages = [];
  const push = (base, firstFrame, length) => {
    if (length <= 0) return;
    if (!windows) {
      usages.push({ ...base, length });
      return;
    }
    for (const [from, to] of windows) {
      const k0 = Math.max(0, from - firstFrame);
      const k1 = Math.min(length, to - firstFrame);
      if (k1 > k0) usages.push({ assetId: base.assetId, start: base.start + k0, length: k1 - k0, loop: base.loop, ...(k0 > 0 && { first: base.start }) });
    }
  };
  for (const scene of composition.scenes) {
    // A template scene may have layers over it.
    for (const layer of scene.layers ?? []) {
      if (layer.element?.id !== VIDEO_ELEMENT_ID || typeof layer.props?.asset !== 'string') continue;
      if (kindOf(kinds, layer.props.asset) !== 'video') continue;
      const length = Math.min(layer.endFrame, scene.durationFrames) - layer.startFrame;
      push(usageOf(layer.props, layer.props.asset), scene.startFrame + layer.startFrame, length);
    }
    if (scene.kind === 'layers') continue;
    const visit = node => {
      if (Array.isArray(node)) {
        node.forEach(visit);
        return;
      }
      if (!isObject(node)) return;
      if (typeof node.asset === 'string' && kindOf(kinds, node.asset) === 'video') {
        push(usageOf(node, node.asset), scene.startFrame, scene.durationFrames);
      }
      for (const value of Object.values(node)) visit(value);
    };
    visit(scene.props);
  }
  return usages;
}

/** Sorted, merged (overlapping or touching) intervals [start, end). Pure. */
export function mergeIntervals(intervals) {
  const sorted = intervals.filter(([s, e]) => e > s).map(([s, e]) => [s, e]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const merged = [];
  for (const [s, e] of sorted) {
    const last = merged.at(-1);
    if (last && s <= last[1]) last[1] = Math.max(last[1], e);
    else merged.push([s, e]);
  }
  return merged;
}

/** Phase-1 ranges per asset: the merged [start, start + length) of its usages. Keys in ascending asset id order. */
export function primaryRanges(usages) {
  const byAsset = new Map();
  for (const usage of usages) {
    if (!byAsset.has(usage.assetId)) byAsset.set(usage.assetId, []);
    byAsset.get(usage.assetId).push([usage.start, usage.start + usage.length]);
  }
  return new Map([...byAsset.keys()].sort().map(id => [id, mergeIntervals(byAsset.get(id))]));
}

/** Frames phase 1 would extract at most (the bound is checked on this number before any FFmpeg run). */
export function plannedFrames(ranges) {
  let total = 0;
  for (const list of ranges.values()) for (const [s, e] of list) total += e - s;
  return total;
}

/**
 * What the extractions so far say about the video: `exact` is N, the frame count at 30 fps, when a range came up
 * short (the smallest such start + produced, should two ever disagree), otherwise null; `extent` is the largest
 * start + produced. `results` are `{ start, length, produced }`.
 */
export function videoExtent(results) {
  let exact = null;
  let extent = 0;
  for (const { start, length, produced } of results) {
    if (produced > 0) extent = Math.max(extent, start + produced);
    if (produced > 0 && produced < length) exact = exact === null ? start + produced : Math.min(exact, start + produced);
  }
  return { exact, extent };
}

/** The indexes present after the extractions, as merged intervals. */
export function presentIntervals(results) {
  return mergeIntervals(results.filter(result => result.produced > 0).map(({ start, produced }) => [start, start + produced]));
}

/** `intervals` minus the present ones and, when N is known, minus [N, ∞). */
export function missingIntervals(intervals, present, exact) {
  const missing = [];
  for (const [s0, e0] of intervals) {
    let s = s0;
    const e = exact === null ? e0 : Math.min(e0, exact);
    for (const [ps, pe] of present) {
      if (s >= e) break;
      if (pe <= s || ps >= e) continue;
      if (ps > s) missing.push([s, ps]);
      s = Math.max(s, pe);
    }
    if (s < e) missing.push([s, e]);
  }
  return missing;
}

/** Every index the usages show once the video has N frames: w, w mod N (loop) or N − 1 (hold). Sorted, unique. */
export function neededIndexes(usages, exact) {
  const needed = new Set();
  for (const { start, length, loop } of usages) {
    for (let wanted = start; wanted < start + length; wanted++) {
      needed.add(wanted < exact ? wanted : loop ? wanted % exact : exact - 1);
    }
  }
  return [...needed].sort((a, b) => a - b);
}

const firstOf = usage => usage.first ?? usage.start;

/** Contiguous runs [a, b) of sorted unique indexes. */
export function indexRuns(indexes) {
  const runs = [];
  for (const index of indexes) {
    const last = runs.at(-1);
    if (last && index === last[1]) last[1]++;
    else runs.push([index, index + 1]);
  }
  return runs;
}

const covers = (present, index) => present.some(([s, e]) => index >= s && index < e);

/**
 * Runs the range rule for every video usage. `extract(assetId, start, length)` extracts [start, start + length)
 * and resolves to the number of frames produced (contiguous from start). `known` maps an asset id to the results of
 * earlier extractions (the API's frame cache); the renderer starts empty. Resolves to a Map
 * assetId → `{ count, results, extracted }` (asset ids ascending); throws VideoFramesError.
 */
export async function resolveVideoFrames({ usages, extract, known = new Map(), limit = MAX_EXTRACTED_FRAMES }) {
  const ranges = primaryRanges(usages);
  const planned = plannedFrames(ranges);
  if (planned > limit) {
    throw new VideoFramesError('frames_limit', 'Os vídeos da composição pedem ' + planned + ' quadros extraídos; o limite é ' + limit
      + ' por render. Encurte as camadas de vídeo ou use menos vídeos ao mesmo tempo.');
  }
  const resolved = new Map();
  for (const [assetId, list] of ranges) {
    const results = [...(known.get(assetId) ?? [])];
    const extracted = [];
    const run = async (start, length) => {
      if (start + length - 1 > MAX_INDEX) {
        throw new VideoFramesError('frames_limit', 'O vídeo ' + assetId + ' pediria o quadro ' + (start + length - 1) + '; o nome do arquivo comporta até ' + MAX_INDEX + '.', assetId);
      }
      const produced = await extract(assetId, start, length);
      const result = { start, length, produced };
      results.push(result);
      extracted.push(result);
    };
    // Phase 1, range by range: a short range fixes N and the next ranges are clipped to it.
    for (const range of list) {
      const { exact } = videoExtent(results);
      for (const [s, e] of missingIntervals([range], presentIntervals(results), exact)) await run(s, e - s);
    }
    let { exact, extent } = videoExtent(results);
    const own = usages.filter(usage => usage.assetId === assetId);
    if (exact === null) {
      // No range came up short, so every range must be complete; a hole means a range produced nothing.
      const holes = missingIntervals(list, presentIntervals(results), null);
      if (holes.length > 0) {
        // Look for the end behind the hole. Each search ends on a frame known not to exist, so one that finds the video
        // comes up short and fixes N. Without a window the usage plays from the hole itself, and there is nothing to look for.
        const inHoles = own.filter(({ start, length }) => holes.some(([s, e]) => start < e && s < start + length));
        const floor = Math.max(Math.min(...inHoles.map(firstOf)), extent - 1);
        for (let [end, step] = [holes[0][0], END_SEARCH_FRAMES]; exact === null && end > floor; step *= 2) {
          const start = Math.max(floor, end - step);
          await run(start, end - start + 1);
          ({ exact, extent } = videoExtent(results));
          end = start;
        }
      }
      if (exact === null && holes.length > 0) {
        throw new VideoFramesError('start_after_end', 'startSeconds depois do fim do vídeo ' + assetId + ': o FFmpeg não extraiu nenhum quadro a partir do início pedido.', assetId);
      }
      if (exact === null) {
        resolved.set(assetId, { count: extent, results, extracted });
        continue;
      }
    }
    // N may come from the cache (API) without any range of THIS composition crossing it. Then a range at or past N is
    // what a fresh extraction (the renderer) would see produce nothing: the same error, so Player and render agree.
    const crossed = list.some(([s, e]) => s < exact && exact < e) || own.some(usage => firstOf(usage) < exact && exact < usage.start + usage.length);
    if (!crossed && own.some(usage => firstOf(usage) >= exact)) {
      throw new VideoFramesError('start_after_end', 'startSeconds depois do fim do vídeo ' + assetId + ' (' + exact + ' quadros a 30 fps).', assetId);
    }
    // Phase 2: wrap (loop) and hold (loop off) indexes not extracted yet.
    const needed = neededIndexes(own, exact);
    const before = presentIntervals(results);
    for (const [s, e] of indexRuns(needed.filter(index => !covers(before, index)))) await run(s, e - s);
    const after = presentIntervals(results);
    if (needed.some(index => !covers(after, index))) {
      throw new VideoFramesError('frames_missing', 'O FFmpeg não produziu todos os quadros do vídeo ' + assetId + ' que a composição mostra.', assetId);
    }
    resolved.set(assetId, { count: exact, results, extracted });
  }
  return resolved;
}

/**
 * Seconds of the whole-second grid origin of an extraction starting at `start`, and how many frames to skip after
 * it. See videoFrameArgs: the origin is 1–2 s before the start (0 below 60), always a whole second.
 */
export function extractionOrigin(start) {
  const base = start >= 60 ? (Math.floor(start / 30) - 1) * 30 : 0;
  return { seconds: base / VIDEO_FRAME_FPS, skip: start - base };
}

/**
 * FFmpeg arguments of one extraction of [start, start + length), written as f-<index>.jpg with the absolute index.
 * Mirrored by the API's frame cache (ClipForge.Api/Services/Animation/AnimationVideoFrameCache.cs): change both.
 *
 * Why not `-ss start/30 -i`: an input seek rebases the timestamps, and the fps filter starts its 30 fps grid at the
 * first decoded frame, so for a source that is not 30 fps (25, 24…) the same index came out as a neighbouring
 * source frame depending on where the range began. Here the timestamps are kept (`-copyts`), the decoder starts at
 * the keyframe before a WHOLE-SECOND origin 1–2 s ahead (`-noaccurate_seek`), `fps=…:start_time=origin` lays the grid
 * on absolute multiples of 1/30 s (frames before the origin are trimmed, a gap at the origin is padded) and `trim`
 * drops the frames between the origin and `start`. The index → image mapping is then the same for every range,
 * so the renderer, the API's cache and a full extraction from 0 agree (tested with 24/25/29.97/50/60 fps sources).
 * The JPEG is full-range BT.601 (what browsers assume for a JPEG), so the scale filter converts from the video's
 * own matrix and range explicitly; without it the colors of a BT.709 video would come out shifted.
 */
export function videoFrameArgs({ input, outputDir, start = 0, length, fps = VIDEO_FRAME_FPS, frame = VERTICAL }) {
  if (!Number.isInteger(start) || start < 0 || !Number.isInteger(length) || length < 1) throw new Error('Intervalo de quadros inválido.');
  const origin = extractionOrigin(start);
  // Extracted frames never exceed the composition frame; smaller videos are not upscaled.
  const scale = `scale=w=min(${frame.width}\\,iw):h=min(${frame.height}\\,ih):force_original_aspect_ratio=decrease`
    + ':in_color_matrix=auto:in_range=auto:out_color_matrix=bt601:out_range=pc:flags=bicubic+accurate_rnd';
  return [
    '-hide_banner', '-nostdin', '-v', 'error', '-y',
    '-ss', String(origin.seconds), '-noaccurate_seek', '-copyts', '-i', input,
    '-an', '-vf', `fps=${fps}:start_time=${origin.seconds},trim=start_frame=${origin.skip},setpts=PTS-STARTPTS,${scale},format=yuvj420p`,
    '-fps_mode', 'passthrough', '-frames:v', String(length),
    '-q:v', '3', '-start_number', String(start),
    path.join(outputDir, 'f-%06d.jpg'),
  ];
}

/** `file://` URL template of an extraction folder, with the `%06d` token the runtime replaces (never percent-encoded). */
export function frameUrlPattern(outputDir) {
  return pathToFileURL(outputDir).href.replace(/\/?$/, '/') + 'f-%06d.jpg';
}

/** Frames FFmpeg wrote for [start, start + length): the contiguous count from `start` (0 when f-<start> is absent). Pure. */
export function countFramesFrom(fileNames, start, length) {
  const found = new Set();
  for (const name of fileNames) {
    const match = FILE_PATTERN.exec(name);
    if (match) found.add(Number(match[1]));
  }
  let count = 0;
  while (count < length && found.has(start + count)) count++;
  return count;
}

/**
 * The frame the runtime mounts and settles in `ready`, before any seek (src/runtime/lifecycle.ts, step 3). Settling
 * decodes every <img> that frame shows, video frames included, so its video frames must exist even when the profile
 * never captures it.
 */
export const MOUNT_FRAME = 0;

/**
 * The absolute frame windows of a profile that draws only part of the composition: the overlay range (v3) and the
 * frames of a `frame` request, always with the mount frame [0, 1) added and merged (sorted, overlapping or touching
 * windows joined). Without it a request that skips frame 0 (frames 10,40,70; an overlay from frame 100) failed in
 * `ready` with runtime.asset_load_failed on f-<index of frame 0>.jpg whenever frame 0 shows a video. Solved here and
 * not in the runtime so the runtime contract (mount at 0) and the bundle stay as they are; the cost is at most one
 * extracted frame per video shown at frame 0. null (the whole composition, frame 0 included) for draft, delivery and
 * lint (its motion pass seeks every frame).
 * Twin of AnimationVideoFrames.ProfileWindows (ClipForge.Core), shared fixtures with a `request` in
 * animation/fixtures/video-frames/cases.json: change both.
 */
export function profileWindows(input) {
  let windows = null;
  if (input.profile === 'overlay' && input.overlay) windows = [[input.overlay.startFrame, input.overlay.endFrame]];
  else if (input.profile === 'frame' && Array.isArray(input.frames)) windows = input.frames.map(frame => [frame, frame + 1]);
  return windows === null ? null : mergeIntervals([[MOUNT_FRAME, MOUNT_FRAME + 1], ...windows]);
}

const RENDER_CODES = { frames_limit: 'render.video_frames_limit', start_after_end: 'render.video_start_after_end', frames_missing: 'render.asset_missing' };

/**
 * Extracts the frames the composition shows of every video asset of the render input and returns the input with
 * `frames` on those assets and the extraction folder added to `allowedRoots` (the page may read it). An input
 * whose composition shows no video is returned as is: renders that do not use video behave exactly as before.
 *
 * `dir` must be empty or absent: the caller owns it (workDir/.renderer/video-frames).
 */
export async function withVideoFrames(input, { dir, cleanup, run = runProcess, limit = maxExtractedFrames(nearestFormat(input.composition)) }) {
  const videos = input.assets.filter(asset => asset.kind === 'video');
  if (videos.length === 0) return input;
  const kinds = new Map(input.assets.map(asset => [asset.assetId.toLowerCase(), asset.kind]));
  const usages = videoUsages(input.composition, kinds, profileWindows(input));
  if (usages.length === 0) return input;
  cleanup?.trackPath(dir);
  const folders = new Map();
  videos.forEach((asset, index) => folders.set(asset.assetId.toLowerCase(), { asset, outputDir: path.join(dir, 'video-' + index) }));
  const extract = async (assetId, start, length) => {
    const { asset, outputDir } = folders.get(assetId);
    await mkdir(outputDir, { recursive: true });
    const args = videoFrameArgs({ input: asset.path, outputDir, start, length, frame: nearestFormat(input.composition) });
    const { code, stderr } = await run(input.ffmpeg.executablePath, args, { cleanup, timeoutMs: longLimitMs(600_000, length) })
      .catch(error => ({ code: -1, stderr: error.message }));
    if (code !== 0) {
      throw new RenderError('render.asset_missing', 'O FFmpeg não extraiu os quadros do vídeo ' + asset.assetId + ' (saída ' + code + '): ' + untrustedTail(stderr, 400),
        { detail: { assetId: asset.assetId } });
    }
    return countFramesFrom(await readdir(outputDir), start, length);
  };
  let resolved;
  try {
    resolved = await resolveVideoFrames({ usages, extract, limit });
  } catch (error) {
    if (!(error instanceof VideoFramesError)) throw error;
    throw new RenderError(RENDER_CODES[error.code], error.message, error.assetId ? { detail: { assetId: error.assetId } } : {});
  }
  return {
    ...input,
    assets: input.assets.map(asset => {
      const found = resolved.get(asset.assetId.toLowerCase());
      return found ? { ...asset, frames: { urlPattern: frameUrlPattern(folders.get(asset.assetId.toLowerCase()).outputDir), count: found.count, fps: VIDEO_FRAME_FPS } } : asset;
    }),
    allowedRoots: [...input.allowedRoots, dir],
  };
}
