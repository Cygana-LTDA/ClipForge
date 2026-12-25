// The registry and the processes are fakes: nothing here reads or writes the real list of the driver.
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { clearGpuNotes, closedNotes, NOTES_KEY, NOTES_OPTION, pidExists } from '../../lib/gpu-notes.mjs';

const BROWSER = 'C:\\cache\\win64-1\\chrome-headless-shell.exe';
const note = (name, exe = BROWSER) => '    ' + name + '    REG_SZ    ExePath?' + exe + '*sta_lo?1*sta_hi?2*compute?*api?DX11*';
const LIST = ['', NOTES_KEY,
  note('51F8*chrome-headless-shell.exe'),                                        // closed: goes
  note('D60*chrome-headless-shell.exe', BROWSER.toUpperCase()),                  // closed, path in another case: goes
  note('1A28*chrome-headless-shell.exe'),                                        // open: stays
  note('51F8*python.exe', 'C:\\Python\\python.exe'),                             // another program
  note('2F8C*chrome-headless-shell.exe', 'C:\\outro\\chrome-headless-shell.exe'), // somebody else's browser
  note('XYZ*chrome-headless-shell.exe'), note('4*chrome-headless-shell.exe'), note('chrome-headless-shell.exe'),
  '    3904*chrome-headless-shell.exe    REG_DWORD    0x1',
  '    3908*chrome-headless-shell.exe    REG_SZ    outra coisa',
  '    (Default)    REG_SZ    ', ''].join('\r\n');
const GONE = ['51F8*chrome-headless-shell.exe', 'D60*chrome-headless-shell.exe'];
const exists = pid => pid === 0x1A28;

async function clear(options, answer = async () => LIST) {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'gpu-notes-'));
  const calls = [];
  const lines = [];
  try {
    const count = await clearGpuNotes({
      browser: BROWSER, dir: path.join(dir, 'private'), platform: 'win32', env: {}, exists, log: line => lines.push(line),
      reg: async args => {
        calls.push(args[0] === 'import' ? { args, text: await readFile(args[1], 'utf16le') } : { args });
        return answer(args);
      },
      ...options,
    });
    return { count, calls, lines, left: calls.filter(call => call.text).some(call => existsSync(call.args[1])) };
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

test('só saem as anotações do navegador deste render cujo processo não existe', () => {
  assert.deepEqual(closedNotes(LIST, { browser: BROWSER, exists }), GONE);
  assert.deepEqual(closedNotes(LIST, { browser: BROWSER, exists: () => true }), []);
});

test('um reg import só apaga os valores escolhidos, na chave do driver, e o arquivo some', async () => {
  const { count, calls, lines, left } = await clear({});
  assert.equal(count, 2);
  assert.deepEqual(calls.map(call => call.args[0]), ['query', 'import']);
  assert.equal(calls[1].text.replace(/^\ufeff/, ''),
    ['Windows Registry Editor Version 5.00', '', '[' + NOTES_KEY + ']', ...GONE.map(name => '"' + name + '"=-'), ''].join('\r\n'));
  assert.equal(left, false);
  assert.match(lines.join('\n'), /^\[lista da placa\] 2 anotação/);
});

test('nada a apagar não escreve no registro', async () => {
  const { count, calls, lines } = await clear({ exists: () => true });
  assert.equal(count, 0);
  assert.deepEqual(calls.map(call => call.args[0]), ['query']);
  assert.equal(lines.length, 1);
});

test('desligada ou fora do Windows, nem lê o registro', async () => {
  for (const options of [{ env: { [NOTES_OPTION]: 'OFF' } }, { platform: 'linux' }]) {
    const { count, calls, lines } = await clear(options);
    assert.deepEqual([count, calls.length, lines.length], [0, 0, 1]);
  }
});

test('sem a chave, sem o reg.exe ou com a escrita negada, o render segue com uma linha no log', async () => {
  const fail = code => { throw Object.assign(new Error('falhou'), { code }); };
  for (const [answer, message] of [
    [() => fail(1), /não tem lista/],
    [() => fail('ENOENT'), /não deu para limpar \(ENOENT\)/],
    [args => (args[0] === 'import' ? fail(5) : LIST), /não deu para limpar \(5\)/],
  ]) {
    const { count, lines, left } = await clear({}, async args => answer(args));
    assert.deepEqual([count, lines.length, left], [0, 1, false]);
    assert.match(lines[0], message);
  }
});

test('processo que existe, ou que não se deixa consultar, conta como aberto', () => {
  const refuse = code => () => { throw Object.assign(new Error(code), { code }); };
  assert.equal(pidExists(process.pid), true);
  assert.equal(pidExists(1000, refuse('EPERM')), true);
  assert.equal(pidExists(1000, refuse('ESRCH')), false);
});
