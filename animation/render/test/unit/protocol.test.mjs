import assert from 'node:assert/strict';
import { test } from 'node:test';
import { evaluate } from '../../lib/browser.mjs';
import { RenderError, ERROR_CODES, exitCodeFor, toRenderError, untrustedHead, untrustedTail } from '../../lib/errors.mjs';
import { ProgressCounter, Protocol, eventLine, progressLine } from '../../lib/protocol.mjs';

// The API's MotionRendering parser: int.TryParse(line, NumberStyles.None).
const apiParsesAsProgress = line => /^[0-9]+$/.test(line);

function capture() {
  const lines = [];
  return { lines, protocol: new Protocol(line => lines.push(line)) };
}

test('linha de progresso só com dígitos ASCII', () => {
  assert.equal(progressLine(0), '0');
  assert.equal(progressLine(1234), '1234');
  assert.throws(() => progressLine(-1));
  assert.throws(() => progressLine(1.5));
});

test('eventos são JSON numa linha e nunca parecem progresso', () => {
  const line = eventLine('warning', { code: 'render.capture_fallback', message: 'linha 1\nlinha 2' });
  assert.ok(!line.includes('\n'));
  assert.deepEqual(JSON.parse(line), { event: 'warning', code: 'render.capture_fallback', message: 'linha 1\nlinha 2' });
  assert.ok(!apiParsesAsProgress(line));
  assert.throws(() => eventLine('progress', {}));
});

test('progresso não decrescente e sem repetição', () => {
  const { lines, protocol } = capture();
  protocol.progress(0);
  protocol.progress(5);
  protocol.progress(5);
  protocol.progress(3);
  protocol.progress(9);
  assert.deepEqual(lines, ['0', '5', '9']);
});

test('result ou error é a última linha; nada sai depois', () => {
  const { lines, protocol } = capture();
  protocol.started({ profile: 'draft', captureMethod: 'beginFrame', encoder: 'h264_amf', environment: {} });
  protocol.phase('capture');
  protocol.progress(10);
  protocol.error(new RenderError('render.stalled', 'parado', { chunk: 2, frame: 610, detail: { worker: 2 } }));
  protocol.progress(11);
  protocol.result({ status: 'completed' });
  protocol.warning('x', 'y');
  assert.equal(lines.length, 4);
  assert.deepEqual(JSON.parse(lines.at(-1)), { event: 'error', code: 'render.stalled', message: 'parado', chunk: 2, frame: 610, detail: { worker: 2 } });
  assert.throws(() => protocol.phase('encode'));
});

test('error sem chunk e quadro omite os campos', () => {
  const { lines, protocol } = capture();
  protocol.error(new RenderError('render.input_invalid', 'ruim'));
  assert.deepEqual(Object.keys(JSON.parse(lines[0])), ['event', 'code', 'message']);
});

test('contador soma os workers, limita a frequência e sempre escreve o total', () => {
  const { lines, protocol } = capture();
  let time = 0;
  const counter = new ProgressCounter(protocol, 10, { intervalMs: 100, now: () => time });
  counter.flush();
  for (let index = 0; index < 5; index++) { time += 30; counter.add(1); }
  // t=120: the first write after the 100 ms interval.
  assert.deepEqual(lines, ['0', '4']);
  for (let index = 0; index < 5; index++) { time += 1; counter.add(1); }
  assert.deepEqual(lines, ['0', '4', '10']);
});

test('códigos de saída do contrato', () => {
  assert.equal(exitCodeFor('render.seek_timeout'), 1);
  assert.equal(exitCodeFor('render.workdir_not_empty'), 2);
  assert.equal(exitCodeFor('render.asset_missing'), 2);
  assert.equal(exitCodeFor('render.gpu_unexpected'), 3);
  assert.equal(exitCodeFor('render.encoder_unavailable'), 3);
  assert.equal(new RenderError('render.browser_mismatch', 'x').exitCode, 3);
  assert.throws(() => new RenderError('render.unknown', 'x'));
  for (const code of ERROR_CODES) assert.match(code, /^render\.[a-z_]+$/);
});

test('erro inesperado vira código estável; saída de processo é truncada e limpa', () => {
  const error = toRenderError(new Error('boom'));
  assert.equal(error.code, 'render.io_failed');
  assert.equal(error.message, 'boom');
  assert.equal(untrustedTail('a\u0000b\u001bc'), 'a b c');
  assert.equal(untrustedTail('x'.repeat(10), 4), '…xxxx');
});

test('a exceção da página guarda o começo, onde está a causa, e não a pilha', async () => {
  const cause = 'Error: runtime.render_failed: a marca pixel não tem a superfície "desk"';
  const description = cause + '\n' + '    at render (file:///C:/runtime/runtime.js:1:234567)\n'.repeat(60);
  assert.ok(untrustedHead(description, 600).startsWith(cause));
  assert.equal(untrustedHead('x'.repeat(10), 4), 'xxxx…');
  const session = { send: async () => ({ exceptionDetails: { exception: { description } } }) };
  await assert.rejects(evaluate(session, 'x'), error => error.message.startsWith(cause) && error.message.length <= 601);
});
