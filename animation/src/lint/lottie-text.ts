/**
 * Text inside a Lottie is drawn from embedded glyph shapes (validate/lottie.ts requires them), so the DOM has paths and
 * no text: the size, contrast and safe-area rules never see it. A clean lint would then read as "the text is fine",
 * so every layer that shows such a file gets a warning that says the text has to be checked by eye.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { LintCodes, type LintIssue } from './types.ts';

interface LottieLayerData {
  ty?: unknown;
  hd?: unknown;
  refId?: unknown;
}

/** Visible text layers the file draws, counted inside the precompositions it uses (an unused one draws nothing). */
export function lottieTextLayers(data: unknown): number {
  const file = data as { layers?: LottieLayerData[]; assets?: { id?: unknown; layers?: LottieLayerData[] }[] };
  const precomps = new Map((file.assets ?? []).filter((asset) => asset.layers).map((asset) => [asset.id, asset.layers!]));
  // A set, not a walk per use: the count says how many text layers to look at, and shared precomps repeat a lot.
  const seen = new Set<unknown>();
  const count = (layers: readonly LottieLayerData[]): number =>
    layers.reduce((total, layer) => {
      if (layer.hd === true) return total;
      if (layer.ty === 5) return total + 1;
      if (layer.ty !== 0 || seen.has(layer.refId)) return total;
      seen.add(layer.refId);
      return total + count(precomps.get(layer.refId) ?? []);
    }, 0);
  return count(file.layers ?? []);
}

/** `assets` are the renderer's, with `data` already read and validated (render/lib/lottie.mjs). */
export function lottieTextIssues(composition: ResolvedComposition, assets: readonly { assetId: string; data?: unknown }[]): LintIssue[] {
  const texts = new Map(assets.filter((asset) => asset.data !== undefined).map((asset) => [asset.assetId.toLowerCase(), lottieTextLayers(asset.data)]));
  const issues: LintIssue[] = [];
  composition.scenes.forEach((scene, i) => {
    if (scene.kind !== 'layers') return;
    scene.layers.forEach((layer, j) => {
      const asset = layer.props.asset;
      const count = typeof asset === 'string' ? (texts.get(asset.toLowerCase()) ?? 0) : 0;
      if (count === 0) return;
      issues.push({
        severity: 'warning',
        code: LintCodes.lottieTextUnmeasured,
        path: `/scenes/${i}/layers/${j}/props/asset`,
        frame: scene.startFrame + layer.startFrame,
        message: `O Lottie tem ${count} camada(s) de texto, que o lint não mede: o texto dele é desenho.`,
        hint: 'Confira tamanho, contraste e área segura nos quadros, ou tire o texto do arquivo e use um elemento de texto por cima.',
      });
    });
  });
  return issues;
}
