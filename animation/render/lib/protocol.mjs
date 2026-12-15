// Stdout protocol of the renderer (docs/index.html#animacao-render-input, "Stdout").
//
// Every stdout line is one of two kinds:
//   - digits only: cumulative frames captured and handed to FFmpeg, summed over
//     workers, never decreasing. MotionRendering's parser (int.TryParse with
//     NumberStyles.None) reads exactly this, so no sign, spaces or separators.
//   - one JSON object with `event`: started | phase | warning | result | error.
// The last JSON line is always exactly one `result` or `error`; after it the
// protocol writes nothing more, even if a late callback tries to.

export const EVENTS = Object.freeze(['started', 'phase', 'warning', 'result', 'error']);
// pack: the overlay profile packing its PNG captures into the MOV.
export const PHASES = Object.freeze(['capture', 'concat', 'mux', 'pack']);

export function progressLine(count) {
  if (!Number.isSafeInteger(count) || count < 0) throw new Error('Progresso inválido: ' + count);
  return String(count);
}

export function eventLine(event, fields = {}) {
  if (!EVENTS.includes(event)) throw new Error('Evento desconhecido: ' + event);
  // JSON.stringify escapes newlines inside strings, so the event stays on one line.
  return JSON.stringify({ event, ...fields });
}

export function errorFields(error) {
  const fields = { code: error.code, message: error.message };
  if (error.chunk !== undefined) fields.chunk = error.chunk;
  if (error.frame !== undefined) fields.frame = error.frame;
  if (error.detail !== undefined) fields.detail = error.detail;
  return fields;
}

export class Protocol {
  // `write` receives one line without the trailing newline.
  constructor(write) {
    this.write = write;
    this.finished = false;
    this.lastProgress = -1;
  }

  #line(text) {
    if (this.finished) return false;
    this.write(text);
    return true;
  }

  progress(count) {
    // Never decreasing and never repeated: a repeated value is noise for the API.
    if (count <= this.lastProgress) return false;
    if (!this.#line(progressLine(count))) return false;
    this.lastProgress = count;
    return true;
  }

  started(fields) { return this.#line(eventLine('started', fields)); }

  phase(name) {
    if (!PHASES.includes(name)) throw new Error('Fase desconhecida: ' + name);
    return this.#line(eventLine('phase', { phase: name }));
  }

  warning(code, message, extra = {}) { return this.#line(eventLine('warning', { code, message, ...extra })); }

  result(fields) {
    const written = this.#line(eventLine('result', fields));
    this.finished = true;
    return written;
  }

  error(error) {
    const written = this.#line(eventLine('error', errorFields(error)));
    this.finished = true;
    return written;
  }
}

// Sums frames from all workers and throttles the digit lines: at most one every
// `intervalMs`, but the final count (== total) is always written at once.
export class ProgressCounter {
  constructor(protocol, total, { intervalMs = 200, now = () => Date.now() } = {}) {
    this.protocol = protocol;
    this.total = total;
    this.intervalMs = intervalMs;
    this.now = now;
    this.count = 0;
    this.lastWrite = -Infinity;
  }

  add(frames = 1) {
    this.count += frames;
    const time = this.now();
    if (this.count >= this.total || time - this.lastWrite >= this.intervalMs) this.flush(time);
  }

  flush(time = this.now()) {
    if (this.protocol.progress(this.count)) this.lastWrite = time;
  }
}
