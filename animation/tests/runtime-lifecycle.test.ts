// Runtime contract checks without a DOM: the boot sequence and seek rules run
// against a fake host that records every call.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { createRuntime, type RuntimeHost } from '../src/runtime/lifecycle.ts';
import { createSeekController } from '../src/runtime/seek.ts';
import { validateDocument } from '../src/validate/document.ts';
import { fixturesRoot, loadContext } from './helpers/fixtures.ts';

function composition(): ResolvedComposition {
  const context = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
  const text = readFileSync(join(fixturesRoot, 'documents', 'valid', 'template-and-layers.json'), 'utf8');
  const result = validateDocument(text, context);
  assert.ok(result.composition);
  return result.composition;
}

function boot(overrides: Record<string, unknown> = {}) {
  return {
    composition: composition(),
    fonts: [
      { token: 'display', family: 'Exo 2', url: 'file:///fonts/Exo2-VF.ttf', weight: '100 900', style: 'normal' },
      { token: 'body', family: 'Exo 2', url: 'file:///fonts/Exo2-VF.ttf', weight: '100 900', style: 'normal' },
    ],
    assets: {
      'e1000000-0000-4000-8000-000000000002': { kind: 'video', url: 'file:///a/v.mp4' },
      'e1000000-0000-4000-8000-000000000001': { kind: 'image', url: 'file:///a/i.png' },
    },
    ...overrides,
  };
}

function fakeHost(options: Partial<RuntimeHost> = {}) {
  const calls: string[] = [];
  const host: RuntimeHost = {
    async loadFont(font) {
      calls.push(`font ${font.token}`);
    },
    async decodeImage(id) {
      calls.push(`image ${id}`);
    },
    checkSupported() {
      calls.push('check');
    },
    mount(frame) {
      calls.push(`mount ${frame}`);
    },
    commit(frame) {
      calls.push(`commit ${frame}`);
    },
    adapters: [
      {
        name: 'fake',
        seek(frame) {
          calls.push(`adapter ${frame}`);
        },
      },
    ],
    async settle(frame) {
      calls.push(`settle ${frame}`);
    },
    ...options,
  };
  return { host, calls };
}

const code = (pattern: string) => (error: unknown) => error instanceof Error && error.message.startsWith(`${pattern}:`);

describe('runtime boot', () => {
  test('exposes the contract and resolves ready in order', async () => {
    const { host, calls } = fakeHost();
    const runtime = createRuntime(boot(), host);
    assert.equal(runtime.contractVersion, 1);
    assert.equal(runtime.durationFrames, 180);
    await runtime.ready;
    // One FontFace for display+body (same face), only image assets decoded,
    // then the first mount and settle.
    assert.deepEqual(calls, ['check', 'font display', 'image e1000000-0000-4000-8000-000000000001', 'mount 0', 'settle 0']);
  });

  test('missing boot rejects ready and seek with runtime.boot_missing', async () => {
    const runtime = createRuntime(undefined, fakeHost().host);
    assert.equal(runtime.contractVersion, 1);
    assert.equal(runtime.durationFrames, 0);
    await assert.rejects(runtime.ready, code('runtime.boot_missing'));
    await assert.rejects(runtime.seek(0), code('runtime.boot_missing'));
  });

  test('malformed composition is runtime.boot_missing', async () => {
    const runtime = createRuntime(boot({ composition: { contract: 'x' } }), fakeHost().host);
    await assert.rejects(runtime.ready, code('runtime.boot_missing'));
  });

  test('font failure rejects with runtime.font_load_failed (no fallback)', async () => {
    const { host, calls } = fakeHost({
      async loadFont() {
        throw new Error('404');
      },
    });
    const runtime = createRuntime(boot(), host);
    await assert.rejects(runtime.ready, code('runtime.font_load_failed'));
    assert.ok(!calls.some((c) => c.startsWith('mount')), 'never mounts without fonts');
  });

  test('image failure rejects with runtime.asset_load_failed', async () => {
    const { host } = fakeHost({
      async decodeImage() {
        throw new Error('decode');
      },
    });
    await assert.rejects(createRuntime(boot(), host).ready, code('runtime.asset_load_failed'));
  });

  test('unsupported composition rejects with runtime.composition_unsupported', async () => {
    const { host } = fakeHost({
      checkSupported() {
        throw new Error('template x@1 não existe neste bundle');
      },
    });
    await assert.rejects(createRuntime(boot(), host).ready, code('runtime.composition_unsupported'));
  });
});

describe('seek', () => {
  test('commits, advances adapters, then settles', async () => {
    const { host, calls } = fakeHost();
    const runtime = createRuntime(boot(), host);
    await runtime.ready;
    calls.length = 0;
    await runtime.seek(75);
    await runtime.seek(3);
    assert.deepEqual(calls, ['commit 75', 'adapter 75', 'settle 75', 'commit 3', 'adapter 3', 'settle 3']);
  });

  test('rejects frames outside 0..durationFrames-1 and non-integers', async () => {
    const runtime = createRuntime(boot(), fakeHost().host);
    await runtime.ready;
    for (const frame of [-1, 180, 1.5, Number.NaN, Number.POSITIVE_INFINITY]) {
      await assert.rejects(runtime.seek(frame), code('runtime.seek_out_of_range'), String(frame));
    }
    await runtime.seek(179);
  });

  test('a seek before the previous one resolves is runtime.seek_concurrent', async () => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const controller = createSeekController({
      durationFrames: 10,
      ready: Promise.resolve(),
      commit: () => undefined,
      adapters: [],
      settle: () => gate,
    });
    const first = controller.seek(1);
    await assert.rejects(controller.seek(2), code('runtime.seek_concurrent'));
    assert.equal(controller.busy, true);
    release();
    await first;
    assert.equal(controller.busy, false);
    await controller.seek(2);
  });

  test('a seek issued before ready waits for it', async () => {
    let open!: () => void;
    const ready = new Promise<void>((resolve) => {
      open = resolve;
    });
    const calls: number[] = [];
    const controller = createSeekController({ durationFrames: 5, ready, commit: (f) => calls.push(f), adapters: [], settle: async () => undefined });
    const pending = controller.seek(4);
    await Promise.resolve();
    assert.deepEqual(calls, []);
    open();
    await pending;
    assert.deepEqual(calls, [4]);
  });

  test('a render exception rejects with runtime.render_failed and frees the controller', async () => {
    let fail = true;
    const controller = createSeekController({
      durationFrames: 5,
      ready: Promise.resolve(),
      commit: () => {
        if (fail) throw new Error('boom');
      },
      adapters: [],
      settle: async () => undefined,
    });
    await assert.rejects(controller.seek(1), code('runtime.render_failed'));
    fail = false;
    await controller.seek(1);
  });
});
