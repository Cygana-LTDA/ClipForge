// Cancellation and cleanup of everything a render starts.
//
// Two ways a render ends early:
//   1. The API cancels by killing the whole process tree (ProcessTreeKiller,
//      TerminateProcess on Windows). No handler runs; the API deletes workDir
//      afterwards. That is why every write stays inside workDir.
//   2. A person or agent interrupts a direct CLI run (Ctrl+C = SIGINT,
//      SIGTERM, SIGBREAK, or stdin closed with --watch-stdin), or the render
//      fails on its own. Then this module kills the FFmpeg children, closes
//      the browsers and deletes the partial files before the process exits.
// Cleanup is idempotent: a second call waits for the first one.
import { rm } from 'node:fs/promises';

export class Cleanup {
  constructor({ remove = target => rm(target, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }), browserCloseMs = 5000 } = {}) {
    this.remove = remove;
    this.browserCloseMs = browserCloseMs;
    this.children = new Set();
    this.browsers = new Set();
    this.paths = new Set();
    this.running = null;
  }

  // Any ChildProcess-like object: { exitCode, signalCode, kill() }.
  trackChild(child) {
    this.children.add(child);
    const forget = () => this.children.delete(child);
    child.once?.('close', forget);
    return child;
  }

  // A puppeteer Browser-like object: { close(), process() }.
  trackBrowser(browser) {
    this.browsers.add(browser);
    return browser;
  }

  forgetBrowser(browser) {
    this.browsers.delete(browser);
  }

  // A path the renderer created and must delete if the render does not complete.
  trackPath(target) {
    this.paths.add(target);
    return target;
  }

  forgetPath(target) {
    this.paths.delete(target);
  }

  // Kills FFmpeg children and closes browsers without touching files. Called
  // as soon as a render fails or is cancelled, so every worker blocked on a
  // CDP call or a pipe write fails fast; may be called more than once.
  async stopProcesses() {
    const failures = [];
    // FFmpeg first: killing it closes its stdin pipe, so a worker blocked on a
    // write fails fast instead of waiting for the browser close.
    for (const child of this.children) {
      if (child.exitCode === null && child.signalCode === null) {
        try { child.kill(); } catch (error) { failures.push(error); }
      }
    }
    const browsers = [...this.browsers];
    this.browsers.clear();
    await Promise.all(browsers.map(browser => this.#closeBrowser(browser, failures)));
    // Children must be gone before their output files can be deleted on Windows.
    await Promise.all([...this.children].map(child => waitForExit(child, 5000)));
    return failures;
  }

  // Stops everything and deletes every tracked path. Idempotent.
  run() {
    this.running ??= this.#run();
    return this.running;
  }

  async #run() {
    const failures = await this.stopProcesses();
    for (const target of this.paths) {
      try { await this.remove(target); } catch (error) { failures.push(error); }
    }
    this.children.clear();
    this.paths.clear();
    return failures;
  }

  async #closeBrowser(browser, failures) {
    let timer;
    try {
      await Promise.race([
        browser.close(),
        new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('close timeout')), this.browserCloseMs); }),
      ]);
    } catch (error) {
      // A hung browser is killed by pid; the pipe transport would otherwise
      // keep the renderer alive.
      try { browser.process()?.kill('SIGKILL'); } catch (killError) { failures.push(killError); }
      if (error.message !== 'close timeout') failures.push(error);
    } finally {
      clearTimeout(timer);
    }
  }
}

function waitForExit(child, ms) {
  if (child.exitCode !== null || child.signalCode !== null || typeof child.once !== 'function') return Promise.resolve();
  return new Promise(resolve => {
    const timer = setTimeout(resolve, ms);
    child.once('close', () => { clearTimeout(timer); resolve(); });
  });
}

// Calls `onCancel(reason)` once on SIGINT, SIGTERM, SIGBREAK (Ctrl+Break on
// Windows) or, with `watchStdin`, when stdin reaches EOF. stdin watching is
// opt-in: the API starts the renderer without redirecting stdin, and an
// inherited NUL/closed stdin would otherwise cancel every render at once.
// Returns a function that removes the handlers.
export function installCancellation({ proc = process, watchStdin = false, onCancel }) {
  let fired = false;
  const fire = reason => {
    if (fired) return;
    fired = true;
    onCancel(reason);
  };
  const handlers = ['SIGINT', 'SIGTERM', 'SIGBREAK'].map(signal => {
    const handler = () => fire(signal);
    proc.on(signal, handler);
    return [signal, handler];
  });
  let stdinHandler = null;
  if (watchStdin && proc.stdin) {
    stdinHandler = () => fire('stdin');
    proc.stdin.on('end', stdinHandler);
    proc.stdin.on('close', stdinHandler);
    proc.stdin.on('data', () => {}); // stdin must flow for 'end' to fire
    proc.stdin.resume?.();
  }
  return () => {
    for (const [signal, handler] of handlers) proc.off(signal, handler);
    if (stdinHandler) {
      proc.stdin.off('end', stdinHandler);
      proc.stdin.off('close', stdinHandler);
      proc.stdin.pause?.();
    }
  };
}
