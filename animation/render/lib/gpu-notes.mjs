// Clears the AMD driver's notes of this renderer's closed browsers (docs/index.html#animacao-renderer, «Lista do
// driver AMD»). The driver keeps one registry value per program that opens the card and rereads all of them at every
// open; a browser's GPU process ends without removing its own. Inside an app with a private registry view 144 notes
// made each open take 7,2 s instead of 0,24 s. The driver drops them by itself only after an hour.
//
// Only a value named `<PID in hex>*chrome-headless-shell.exe` whose ExePath is the browser of this render and whose
// PID does not exist goes away. A PID that exists is kept even when Windows gave it to another program: telling them
// apart costs a process listing, and the driver drops the note later. Never throws: the render goes on either way.
import { execFile } from 'node:child_process';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const NOTES_KEY = 'HKEY_CURRENT_USER\\SOFTWARE\\AMD\\HKIDs';
export const NOTES_OPTION = 'CLIPFORGE_GPU_NOTES_CLEANUP';
// The API copies the lines that start with this to its own log (AnimationRendererProcess.cs).
export const NOTES_LOG_PREFIX = '[lista da placa] ';
const NOTE = /^\s+([0-9A-F]{1,8})\*chrome-headless-shell\.exe\s+REG_SZ\s+ExePath\?([^*]+)\*/;
// Reading a full list is as slow as one open of the card.
const REG_TIMEOUT_MS = 15_000;

/** The names, in the output of `reg query`, of the notes of `browser` whose program is closed. In doubt, not listed. */
export function closedNotes(text, { browser, exists }) {
  const names = [];
  for (const line of text.split(/\r?\n/)) {
    const note = NOTE.exec(line);
    if (!note || note[2].toLowerCase() !== path.win32.normalize(browser).toLowerCase()) continue;
    const pid = Number.parseInt(note[1], 16);
    if (pid > 4 && !exists(pid)) names.push(note[1] + '*chrome-headless-shell.exe');
  }
  return names;
}

/** `.reg` text that deletes these values: one `reg import` for all of them, instead of one process each. */
export function deletionFile(names) {
  return ['Windows Registry Editor Version 5.00', '', '[' + NOTES_KEY + ']', ...names.map(name => '"' + name + '"=-'), ''].join('\r\n');
}

export function pidExists(pid, kill = process.kill) {
  try {
    kill(pid, 0);
    return true;
  } catch (error) {
    return error.code !== 'ESRCH';       // EPERM and anything unknown: it may be open
  }
}

function runReg(args, signal) {
  const reg = path.win32.join(process.env.SystemRoot ?? 'C:\\Windows', 'System32', 'reg.exe');
  return new Promise((resolve, reject) => {
    execFile(reg, args, { windowsHide: true, encoding: 'latin1', maxBuffer: 16 * 1024 * 1024, timeout: REG_TIMEOUT_MS, signal },
      (error, stdout) => (error ? reject(error) : resolve(stdout)));
  });
}

/** Runs before the first browser of a render and returns how many notes it deleted. */
export async function clearGpuNotes({
  browser, dir, signal, platform = process.platform, env = process.env, reg = runReg, exists = pidExists,
  log = line => process.stderr.write(line + '\n'), now = () => Date.now(),
}) {
  const say = message => log(NOTES_LOG_PREFIX + message);
  if ((env[NOTES_OPTION] ?? '').trim().toLowerCase() === 'off') return say('limpeza desligada por ' + NOTES_OPTION), 0;
  if (platform !== 'win32') return say('fora do Windows, nada a limpar'), 0;
  const started = now();
  let names = [];
  try {
    let text;
    try {
      text = await reg(['query', NOTES_KEY], signal);
    } catch (error) {
      if (error.code !== 1) throw error;             // reg.exe exits with 1 when the key does not exist
      return say('o driver não tem lista, nada a limpar'), 0;
    }
    names = closedNotes(text, { browser, exists });
    if (names.length > 0) {
      const file = path.join(dir, 'gpu-notes.reg');
      await mkdir(dir, { recursive: true });
      await writeFile(file, '\ufeff' + deletionFile(names), 'utf16le');
      try {
        await reg(['import', file], signal);
      } finally {
        await rm(file, { force: true });
      }
    }
  } catch (error) {
    return say('não deu para limpar (' + String(error.code ?? error.message).slice(0, 80) + '); o render segue'), 0;
  }
  say(names.length + ' anotação(ões) de navegadores fechados apagada(s) em ' + (now() - started) + ' ms');
  return names.length;
}
