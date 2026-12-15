/**
 * Render environment: brand colors, loaded font families and asset URLs.
 * The renderer builds it from `__clipforgeBoot`; the Studio Player builds it
 * from the API. Components resolve color tokens and fonts through these hooks
 * so the same component draws the same frame in both.
 */

import { createContext, useContext, type ReactNode } from 'react';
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

export function EnvironmentProvider({ value, children }: { value: RenderEnvironment; children?: ReactNode }) {
  return <EnvironmentContext.Provider value={value}>{children}</EnvironmentContext.Provider>;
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
