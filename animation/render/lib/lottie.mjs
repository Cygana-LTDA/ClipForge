// Lottie assets (`media.lottie`): the page cannot read files, so the renderer hands it the parsed animation in
// boot.assets[id].data (src/runtime/contract.ts).
//
// The file is checked again here with the validator of the package (src/validate/lottie.ts, twin of the C# one that
// ran at import): the input may come from a direct CLI run, and a file the player draws only in part must stop
// before any browser starts. The hash is compared on the very bytes that are parsed.
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { RenderError } from './errors.mjs';

const MAX_REPORTED = 20;

async function loadValidator() {
  try {
    return await import('../../src/validate/lottie.ts');
  } catch (error) {
    throw new RenderError('render.validator_unavailable', 'Não foi possível carregar animation/src/validate/lottie.ts (exige Node com suporte a TypeScript, 22.18 ou mais novo): ' + error.message);
  }
}

/** The input with `data` on every `lottie` asset; the same object when there is none. */
export async function withLottieData(input) {
  if (!input.assets.some(asset => asset.kind === 'lottie')) return input;
  const { validateLottie } = await loadValidator();
  const assets = [];
  for (const asset of input.assets) {
    if (asset.kind !== 'lottie') {
      assets.push(asset);
      continue;
    }
    let bytes;
    try {
      bytes = await readFile(asset.path);
    } catch (error) {
      throw new RenderError('render.asset_missing', 'Não foi possível ler o Lottie ' + asset.assetId + ': ' + error.message, { detail: { assetId: asset.assetId } });
    }
    const actual = createHash('sha256').update(bytes).digest('hex');
    if (actual !== asset.sha256) {
      throw new RenderError('render.asset_missing', 'O Lottie ' + asset.assetId + ' mudou durante o preflight (' + actual + ' ≠ ' + asset.sha256 + ').', { detail: { assetId: asset.assetId, reason: 'sha256' } });
    }
    const { issues } = validateLottie(bytes);
    if (issues.length > 0) {
      const [first] = issues;
      throw new RenderError('render.lottie_invalid', 'O Lottie ' + asset.assetId + ' não é aceito: ' + first.code + ' em "' + first.path + '": ' + first.message + (issues.length > 1 ? ' (e mais ' + (issues.length - 1) + ')' : ''),
        { detail: { assetId: asset.assetId, issues: issues.slice(0, MAX_REPORTED).map(({ code, path, message }) => ({ code, path, message })) } });
    }
    assets.push({ ...asset, data: JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, '')) });
  }
  return { ...input, assets };
}
