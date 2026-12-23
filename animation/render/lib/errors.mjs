// Stable error codes of the renderer and their exit codes.
//
// Normative source: docs/index.html#animacao-render-input (table "Saída").
// The API maps the exit code to the job outcome and shows `code` to agents, so
// codes are never renamed; a new failure mode gets a new code and a doc update.

export const EXIT_OK = 0;
export const EXIT_RENDER = 1; // render failed; partial files already removed
export const EXIT_INPUT = 2; // invalid input; nothing was started
export const EXIT_ENVIRONMENT = 3; // the machine lacks something the input needs

const EXIT_BY_CODE = new Map([
  ['render.runtime_not_ready', EXIT_RENDER],
  ['render.runtime_error', EXIT_RENDER],
  ['render.seek_timeout', EXIT_RENDER],
  ['render.request_blocked', EXIT_RENDER],
  ['render.capture_failed', EXIT_RENDER],
  ['render.frame_size_mismatch', EXIT_RENDER],
  ['render.encoder_failed', EXIT_RENDER],
  ['render.stalled', EXIT_RENDER],
  ['render.concat_failed', EXIT_RENDER],
  ['render.io_failed', EXIT_RENDER],
  // Overlay profile only: a capture came back without an alpha channel (8-bit RGBA PNG expected).
  ['render.overlay_not_rgba', EXIT_RENDER],
  // Not in the F1 table: SIGINT/SIGTERM/stdin close. The API itself cancels by
  // killing the process tree (no event is written then); this code only shows
  // up when a person or agent interrupts a direct CLI run.
  ['render.cancelled', EXIT_RENDER],
  ['render.input_invalid', EXIT_INPUT],
  ['render.workdir_not_empty', EXIT_INPUT],
  ['render.path_outside_roots', EXIT_INPUT],
  ['render.font_missing', EXIT_INPUT],
  ['render.asset_missing', EXIT_INPUT],
  // Video frames (lib/video-frames.mjs): the composition plans more than MAX_EXTRACTED_FRAMES extracted frames, or a
  // video usage starts after the end of its video (startSeconds); both are properties of the input, found before any
  // browser starts.
  ['render.video_frames_limit', EXIT_INPUT],
  ['render.video_start_after_end', EXIT_INPUT],
  // A Lottie asset outside what the player draws (lib/lottie.mjs); `detail.issues` has the code and the pointer.
  ['render.lottie_invalid', EXIT_INPUT],
  ['render.browser_missing', EXIT_ENVIRONMENT],
  ['render.browser_mismatch', EXIT_ENVIRONMENT],
  ['render.gpu_unexpected', EXIT_ENVIRONMENT],
  ['render.ffmpeg_missing', EXIT_ENVIRONMENT],
  ['render.encoder_unavailable', EXIT_ENVIRONMENT],
  ['render.bundle_mismatch', EXIT_ENVIRONMENT],
  // Lint profile only: the Node running the renderer cannot load the TypeScript analyzers (animation/src/lint).
  ['render.lint_unavailable', EXIT_ENVIRONMENT],
  // Only with a Lottie asset: the same limit of Node, for animation/src/validate/lottie.ts.
  ['render.validator_unavailable', EXIT_ENVIRONMENT],
]);

export const ERROR_CODES = [...EXIT_BY_CODE.keys()];

export function exitCodeFor(code) {
  return EXIT_BY_CODE.get(code) ?? EXIT_RENDER;
}

// A failure the renderer reports as one `error` event. `chunk`, `frame` and
// `detail` are optional and only serialized when present.
export class RenderError extends Error {
  constructor(code, message, { chunk, frame, detail, cause } = {}) {
    super(message, cause ? { cause } : undefined);
    if (!EXIT_BY_CODE.has(code)) throw new Error('Código de erro desconhecido: ' + code);
    this.name = 'RenderError';
    this.code = code;
    if (chunk !== undefined) this.chunk = chunk;
    if (frame !== undefined) this.frame = frame;
    if (detail !== undefined) this.detail = detail;
  }

  get exitCode() {
    return exitCodeFor(this.code);
  }
}

// Anything thrown that is not a RenderError becomes `fallbackCode`, keeping
// the original message; unexpected exceptions must still end in one `error`.
export function toRenderError(error, fallbackCode = 'render.io_failed') {
  if (error instanceof RenderError) return error;
  const message = error instanceof Error ? error.message : String(error);
  return new RenderError(fallbackCode, message, { cause: error instanceof Error ? error : undefined });
}

const withoutControls = text => String(text ?? '').replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, ' ').trim();

// Process output (FFmpeg stderr, Chromium exceptions) is untrusted: keep a
// bounded tail without control characters before it goes into an event.
export function untrustedTail(text, max = 1500) {
  const clean = withoutControls(text);
  return clean.length > max ? '…' + clean.slice(-max) : clean;
}

// A JavaScript exception says what went wrong in its first line and then lists the stack: its beginning is
// what to keep, unlike the output of a process, whose cause comes last.
export function untrustedHead(text, max = 1500) {
  const clean = withoutControls(text);
  return clean.length > max ? clean.slice(0, max) + '…' : clean;
}
