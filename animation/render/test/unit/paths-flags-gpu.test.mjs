import assert from 'node:assert/strict';
import path from 'node:path';
import { test } from 'node:test';
import { chromiumLuid, parseAdapters, pickDiscrete } from '../../lib/adapters.mjs';
import { BEGIN_FRAME_ARGS, chromiumArgs } from '../../lib/flags.mjs';
import { checkGpu, classifyRenderer } from '../../lib/gpu.mjs';
import { imageSize } from '../../lib/image.mjs';
import { checkRequestUrl, isFilesystemRoot, isInside, isStrictAbsolute } from '../../lib/paths.mjs';

const win = path.win32;
const ROOTS = ['C:/ClipForge/animation/dist/runtime', 'C:\\ClipForge\\skills\\brands'];

test('allow-list: file:// dentro das raízes e data: passam', () => {
  assert.equal(checkRequestUrl('file:///C:/ClipForge/animation/dist/runtime/index.html', ROOTS, win).allowed, true);
  assert.equal(checkRequestUrl('file:///C:/ClipForge/animation/dist/runtime/assets/app.js?v=1#x', ROOTS, win).allowed, true);
  assert.equal(checkRequestUrl('file:///c:/clipforge/SKILLS/brands/pixel/fonts/Exo2-VF.ttf', ROOTS, win).allowed, true, 'NTFS não diferencia maiúsculas');
  assert.equal(checkRequestUrl('file:///C:/ClipForge/skills/brands/a%20b.png', ROOTS, win).allowed, true);
  assert.equal(checkRequestUrl('data:image/png;base64,AAAA', ROOTS, win).allowed, true);
});

test('allow-list: rede, outros esquemas e arquivos fora das raízes falham', () => {
  for (const url of [
    'https://fonts.googleapis.com/css2?family=Inter',
    'http://127.0.0.1:5187/api/health',
    'ws://localhost:1234',
    'blob:null/1234',
    'chrome://gpu',
    'file:///C:/ClipForge/animation/dist/runtime-evil/x.js',
    'file:///C:/ClipForge/animation/dist/runtime/../secrets.txt',
    'file:///C:/ClipForge/animation/dist/runtime/%2e%2e/%2e%2e/data/x.db',
    'file:///D:/ClipForge/animation/dist/runtime/index.html',
    'file://server/share/x.png',
    'not a url',
  ]) {
    assert.equal(checkRequestUrl(url, ROOTS, win).allowed, false, url);
  }
});

test('regras de caminho do Windows', () => {
  assert.equal(isStrictAbsolute('C:/a/b', win), true);
  assert.equal(isStrictAbsolute('\\\\server\\share\\x', win), true);
  assert.equal(isStrictAbsolute('\\a\\b', win), false);
  assert.equal(isStrictAbsolute('a/b', win), false);
  assert.equal(isStrictAbsolute('', win), false);
  assert.equal(isInside('C:/a/b/c.txt', 'c:\\A', win), true);
  assert.equal(isInside('C:/a', 'C:/a/', win), true);
  assert.equal(isInside('C:/a-b/c', 'C:/a', win), false);
  assert.equal(isInside('C:/..a/c', 'C:/', win), true);
  assert.equal(isInside('D:/a', 'C:/a', win), false);
  assert.equal(isFilesystemRoot('C:/', win), true);
  assert.equal(isFilesystemRoot('C:\\', win), true);
  assert.equal(isFilesystemRoot('C:/ClipForge', win), false);
});

test('flags base: Graphite desligado, texto em escala de cinza, rede bloqueada', () => {
  for (const gpuMode of ['gpu', 'software']) {
    const args = chromiumArgs({ gpuMode, beginFrame: false });
    for (const flag of ['--disable-features=SkiaGraphite', '--disable-lcd-text', '--disable-threaded-animation', '--disable-threaded-scrolling',
      '--disable-checker-imaging', '--disable-image-animation-resync', '--proxy-server=127.0.0.1:9', '--window-size=1080,1920']) {
      assert.ok(args.includes(flag), gpuMode + ': ' + flag);
    }
  }
});

test('modo gpu com LUID decimal; modo software sem nenhuma flag de GPU', () => {
  const gpu = chromiumArgs({ gpuMode: 'gpu', adapterLuid: '0,85225', beginFrame: true });
  for (const flag of ['--use-angle=d3d11', '--enable-gpu-rasterization', '--ignore-gpu-blocklist', '--use-adapter-luid=0,85225', ...BEGIN_FRAME_ARGS]) assert.ok(gpu.includes(flag), flag);
  assert.ok(!chromiumArgs({ gpuMode: 'gpu', adapterLuid: null, beginFrame: false }).some(flag => flag.startsWith('--use-adapter-luid')));
  const software = chromiumArgs({ gpuMode: 'software', beginFrame: false });
  assert.ok(software.includes('--disable-gpu'));
  assert.ok(!software.some(flag => /use-angle|gpu-rasterization|gpu-blocklist|adapter-luid|begin-frame/.test(flag)));
  assert.throws(() => chromiumArgs({ gpuMode: 'auto', beginFrame: false }));
});

test('rascunho força a escala 2/3 no lançamento; entrega não', () => {
  assert.ok(chromiumArgs({ gpuMode: 'gpu', beginFrame: true, deviceScaleFactor: 0.6666667 }).includes('--force-device-scale-factor=0.6666667'));
  assert.ok(!chromiumArgs({ gpuMode: 'gpu', beginFrame: true, deviceScaleFactor: 1 }).some(flag => flag.startsWith('--force-device-scale-factor')));
});

test('LUID do DXGI em decimal e escolha da placa dedicada', () => {
  const adapters = parseAdapters('\uFEFF[{"index":0,"description":"AMD Radeon RX 9060 XT","vendorId":4098,"deviceId":30096,"dedicatedVideoMemory":8439103488,"luidHigh":0,"luidLow":85225,"flags":0},'
    + '{"index":1,"description":"AMD Radeon(TM) Graphics","vendorId":4098,"deviceId":5710,"dedicatedVideoMemory":509374464,"luidHigh":0,"luidLow":93903,"flags":0},'
    + '{"index":2,"description":"Microsoft Basic Render Driver","vendorId":5140,"deviceId":140,"dedicatedVideoMemory":0,"luidHigh":0,"luidLow":93828,"flags":2}]');
  assert.deepEqual(adapters.map(adapter => adapter.luid), ['0,85225', '0,93903', '0,93828']);
  assert.equal(adapters[2].software, true);
  assert.equal(pickDiscrete(adapters).description, 'AMD Radeon RX 9060 XT');
  assert.equal(pickDiscrete(adapters, 'Radeon(TM)').description, 'AMD Radeon(TM) Graphics');
  assert.equal(chromiumLuid(-1, 0xffffffff), '-1,4294967295');
  assert.throws(() => parseAdapters('[{"description":"x"}]'));
});

const RX = 'ANGLE (AMD, AMD Radeon RX 9060 XT (0x00007590) Direct3D11 vs_5_0 ps_5_0, D3D11)';

test('GPU: RX aceita; WARP, SwiftShader, iGPU e WebGL desligado falham no modo gpu', () => {
  const info = renderer => ({ webgl: renderer ? { vendor: 'x', renderer } : null, webgl2: renderer ? { vendor: 'x', renderer } : null });
  assert.deepEqual(checkGpu(info(RX), { mode: 'gpu', expectedAdapter: 'Radeon RX 9060 XT' }), { ok: true, renderer: RX });
  assert.equal(checkGpu(info('ANGLE (Microsoft, Microsoft Basic Render Driver Direct3D11 vs_5_0 ps_5_0, D3D11)'), { mode: 'gpu', expectedAdapter: null }).ok, false);
  assert.equal(checkGpu(info('ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)), SwiftShader driver)'), { mode: 'gpu', expectedAdapter: null }).ok, false);
  assert.match(checkGpu(info('ANGLE (AMD, AMD Radeon(TM) Graphics (0x0000164E) Direct3D11 vs_5_0 ps_5_0, D3D11)'), { mode: 'gpu', expectedAdapter: 'Radeon RX 9060 XT' }).reason, /esperado/);
  assert.match(checkGpu(info(null), { mode: 'gpu', expectedAdapter: null }).reason, /hexadecimal/);
  assert.equal(checkGpu(info(null), { mode: 'software', expectedAdapter: null }).ok, true);
  assert.equal(classifyRenderer(RX), 'hardware');
});

test('tamanho de PNG e JPEG pelo cabeçalho', () => {
  const png = Buffer.alloc(33);
  png.writeUInt32BE(0x89504e47, 0);
  png.writeUInt32BE(0x0d0a1a0a, 4);
  png.writeUInt32BE(13, 8);
  png.write('IHDR', 12, 'latin1');
  png.writeUInt32BE(1080, 16);
  png.writeUInt32BE(1920, 20);
  assert.deepEqual(imageSize(png), { format: 'png', width: 1080, height: 1920 });
  // SOI, APP0 (length 16), SOF0 with height 1280 and width 720.
  const jpeg = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10, ...Buffer.alloc(14), 0xff, 0xc0, 0x00, 0x11, 0x08, 0x05, 0x00, 0x02, 0xd0, 0x03, ...Buffer.alloc(9)]);
  assert.deepEqual(imageSize(jpeg), { format: 'jpeg', width: 720, height: 1280 });
  assert.equal(imageSize(Buffer.from('GIF89a')), null);
});
