/**
 * Surfaces: the named grounds of a brand, each with the inks that read on it. A scene has one, declared
 * by its ground layer (`surface` of texture.brand-ground); without one it is `dark`, the ground every
 * piece had before surfaces existed.
 */
import type { Brand, BrandSurface, CaptionPair, SurfaceName } from './types.ts';

/**
 * The dark ground of the manuals. The kit only says how strong its texture and its glow are, and the fill
 * of the solution caption when white does not read on its accent.
 */
export function darkSurface(light: { texture: number; glow: number; topLight?: number; solution?: string }): BrandSurface {
  return {
    ground: 'bg',
    ink: 'fg',
    inkSoft: 'lightGray',
    accent: 'accentHi',
    outline: 'accent',
    track: 'gray600',
    card: { fill: 'graphite', borderColor: 'fg', borderAlpha: 0.1 },
    block: { fill: 'facet', ink: 'fg' },
    // Decision of 21/12/2026 (docs/identidade-animacao-lotus.md, "Texto cinético e legenda").
    caption: { problem: { fill: 'accentHi', ink: 'bg' }, solution: { fill: light.solution ?? 'accent', ink: 'fg' } },
    texture: { color: 'fg', alpha: light.texture },
    glow: { color: 'accent', alpha: light.glow },
    topLight: light.topLight ?? 0,
    logo: 'color',
  };
}

/** A surface with every color as #RRGGBB, and the kit's neutral tokens as they read on it. */
export type ResolvedSurface = BrandSurface & { name: SurfaceName; tokens: Readonly<Record<string, string>> };

/** Tokens that change with the ground. The others (accent, facet, data.*) are the same color anywhere. */
const NEUTRALS = ['bg', 'fg', 'lightGray', 'muted', 'gray600', 'graphite', 'accentHi'] as const;

/**
 * Resolves a surface of the kit. On another surface the neutral tokens change with it, so an element, or
 * a document, that asks for `fg` gets the ink of the ground it is on. On `dark` they keep the kit's values
 * one by one (`muted` and `lightGray` are different grays there), so nothing published changes.
 */
export function resolveSurface(brand: Brand, name: SurfaceName): ResolvedSurface {
  const surface = Object.hasOwn(brand.surfaces, name) ? brand.surfaces[name] : undefined;
  if (!surface) {
    throw new Error(`runtime.render_failed: a marca ${brand.id} não tem a superfície "${name}"; o kit tem ${Object.keys(brand.surfaces).join(', ')}`);
  }
  const hex = (value: string): string => {
    const color = value.startsWith('#') ? value : brand.colors[value];
    if (color === undefined) throw new Error(`runtime.render_failed: token de cor "${value}" fora da marca`);
    return color;
  };
  const pair = (value: CaptionPair): CaptionPair => ({
    fill: hex(value.fill),
    ink: hex(value.ink),
    ...(value.ring && { ring: { ...value.ring, color: hex(value.ring.color) } }),
  });
  const resolved = {
    ...surface,
    ground: hex(surface.ground),
    ink: hex(surface.ink),
    inkSoft: hex(surface.inkSoft),
    accent: hex(surface.accent),
    outline: hex(surface.outline),
    track: hex(surface.track),
    card: { ...surface.card, fill: hex(surface.card.fill), borderColor: hex(surface.card.borderColor) },
    block: { fill: hex(surface.block.fill), ink: hex(surface.block.ink) },
    caption: { problem: pair(surface.caption.problem), solution: pair(surface.caption.solution) },
    texture: { ...surface.texture, color: hex(surface.texture.color) },
    glow: { ...surface.glow, color: hex(surface.glow.color) },
  };
  const { ground, ink, inkSoft, track, card, accent } = resolved;
  const roles: Record<(typeof NEUTRALS)[number], string> = { bg: ground, fg: ink, lightGray: inkSoft, muted: inkSoft, gray600: track, graphite: card.fill, accentHi: accent };
  const tokens = Object.fromEntries(NEUTRALS.map((token) => [token, name === 'dark' ? hex(token) : roles[token]]));
  return { ...resolved, name, tokens };
}
