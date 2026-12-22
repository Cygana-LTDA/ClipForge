import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { buildBoot } from '../../lib/browser.mjs';
import { exitCodeFor } from '../../lib/errors.mjs';
import { withLottieData } from '../../lib/lottie.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const { base } = JSON.parse(readFileSync(path.join(here, '..', '..', '..', 'fixtures', 'lottie', 'cases.json'), 'utf8'));
const ID = 'e1000000-0000-4000-8000-000000000004';
const image = { assetId: 'e1000000-0000-4000-8000-000000000001', kind: 'image', path: 'C:\\roots\\a\\img.jpg', sha256: 'a'.repeat(64) };

async function input(t, text) {
  const dir = await mkdtemp(path.join(tmpdir(), 'clipforge-lottie-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const file = path.join(dir, 'content.json');
  await writeFile(file, text);
  return { profile: 'draft', composition: {}, fonts: [], assets: [image, { assetId: ID, kind: 'lottie', path: file, sha256: createHash('sha256').update(text).digest('hex') }] };
}

const failure = async (value, code, exit) => {
  const error = await withLottieData(value).then(() => null, caught => caught);
  assert.equal(error?.code, code);
  assert.equal(exitCodeFor(code), exit);
  return error;
};

test('sem Lottie a entrada passa sem mudança', async () => {
  const value = { assets: [image] };
  assert.equal(await withLottieData(value), value);
  assert.equal('data' in buildBoot({ profile: 'draft', composition: {}, fonts: [], assets: [image] }).assets[image.assetId], false);
});

test('a animação validada vai no boot, também com BOM', async t => {
  for (const text of [JSON.stringify(base), '\uFEFF' + JSON.stringify(base)]) {
    const boot = buildBoot(await withLottieData(await input(t, text)));
    assert.equal(boot.assets[ID].kind, 'lottie');
    assert.deepEqual(boot.assets[ID].data, base);
  }
});

test('Lottie recusado para antes do navegador, com o caminho do erro', async t => {
  const refused = { ...base, layers: [{ ...base.layers[0], ef: [{ ty: 29 }] }, ...base.layers.slice(1)] };
  const error = await failure(await input(t, JSON.stringify(refused)), 'render.lottie_invalid', 2);
  assert.match(error.message, /lottie\.feature_unsupported em "\/layers\/0\/ef\/0"/);
  assert.deepEqual(error.detail.issues.map(({ code, path: at }) => [code, at]), [['lottie.feature_unsupported', '/layers/0/ef/0']]);
});

test('arquivo trocado depois do preflight ou ausente', async t => {
  const value = await input(t, JSON.stringify(base));
  value.assets[1].sha256 = 'b'.repeat(64);
  await failure(value, 'render.asset_missing', 2);
  value.assets[1].path += '.nada';
  await failure(value, 'render.asset_missing', 2);
});
