/**
 * Render environment: brand colors, loaded font families and asset URLs.
 * The renderer builds it from `__clipforgeBoot`; the Studio Player builds it
 * from the API. Components resolve color tokens and fonts through these hooks
 * so the same component draws the same frame in both.
 */

import { createContext, useContext, type ReactNode } from 'react';
import { findBrand } from '../brand/index.ts';
import type { Brand } from '../brand/types.ts';
import type { BootAsset } from './contract.ts';

export interface RenderEnvironment {
  /** Token -> #RRGGBB of the composition's brand. */
  colors: Readonly<Record<string, string>>;
  /** Font token (display, body, ...) -> CSS family name, as loaded by FontFace. */
  fonts: Readonly<Record<string, string>>;
  /** Asset id -> URL and kind. */
  assets: Readonly<Record<string, BootAsset>>;
  /** Overlay mode: the composition root paints no background (boot `background: 'transparent'`). */
  transparent?: boolean;
}

const EnvironmentContext = createContext<RenderEnvironment | null>(null);
const BrandContext = createContext<string | null>(null);

/**
 * `brand` is the id in the document. <Composition> passes it, so every host (renderer, Studio
 * Player, golden page) gets the brand's movement without carrying it in its environment.
 */
export function EnvironmentProvider({ value, brand, children }: { value: RenderEnvironment; brand?: string; children?: ReactNode }) {
  return (
    <EnvironmentContext.Provider value={value}>
      <BrandContext.Provider value={brand ?? null}>{children}</BrandContext.Provider>
    </EnvironmentContext.Provider>
  );
}

/**
 * The brand of the document as code: its motion, gesture and look, which are not in the manifest.
 * Colors and fonts still come from `useColor` and `useFontFamily`.
 */
export function useBrand(): Brand {
  const id = useContext(BrandContext);
  const brand = id === null ? undefined : findBrand(id);
  if (!brand) throw new Error(`runtime.composition_unsupported: marca "${id ?? ''}" não existe neste bundle`);
  return brand;
}

/** Motion tokens of the document's brand. An entry published before 21/12/2026 uses MOTION_V1 instead (brand/motion-v1.ts). */
export function useBrandMotion(): Brand['motion'] {
  return useBrand().motion;
}

export function useEnvironment(): RenderEnvironment {
  const env = useContext(EnvironmentContext);
  if (!env) throw new Error('useEnvironment() fora de uma <Composition>');
  return env;
}

const HEX = /^#[0-9a-fA-F]{6}$/;

/** Resolves a color prop (token or #RRGGBB). Unknown tokens throw: the document was not validated. */
export function useColor(value: string): string {
  const { colors } = useEnvironment();
  if (HEX.test(value)) return value;
  const color = colors[value];
  if (color === undefined) throw new Error(`runtime.render_failed: token de cor "${value}" fora da marca`);
  return color;
}

/** CSS font-family for a font token. There is no fallback family by design. */
export function useFontFamily(token: 'display' | 'body' | (string & {})): string {
  const { fonts } = useEnvironment();
  const family = fonts[token];
  if (family === undefined) throw new Error(`runtime.render_failed: fonte "${token}" não carregada`);
  return `"${family.replace(/["\\]/g, '')}"`;
}

/** The asset (kind, URL and, for a video, its extracted frames) referenced by an asset prop. */
export function useAsset(assetId: string): BootAsset {
  const { assets } = useEnvironment();
  const asset = assets[assetId] ?? assets[assetId.toLowerCase()];
  if (!asset) throw new Error(`runtime.render_failed: asset ${assetId} ausente do boot`);
  return asset;
}

/** URL of an asset referenced by an asset prop. */
export function useAssetUrl(assetId: string): string {
  return useAsset(assetId).url;
}
