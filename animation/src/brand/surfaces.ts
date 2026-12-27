/**
 * Surfaces: the named grounds of a brand, each with the inks that read on it. A scene has one, declared
 * by its ground layer (`surface` of texture.brand-ground); without one it is `dark`, the ground every
 * piece had before surfaces existed.
 */
import type { Brand, BrandSurface, CaptionPair, KeywordShape, SurfaceName } from './types.ts';

/**
 * The dark ground of the manuals. The kit only says how strong its texture and its glow are, the fill of
 * the solution caption when white does not read on its accent, and how its keyword stands out.
 */
export function darkSurface(light: { texture: number; glow: number; topLight?: number; solution?: string; keyword?: KeywordShape }): BrandSurface {
  return {
    ground: 'bg',
    ink: 'fg',
    inkSoft: 'lightGray',
    accent: 'accentHi',
    outline: 'accent',
    track: 'gray600',
    card: { fill: 'graphite', ink: 'fg', inkSoft: 'lightGray', accent: 'accentHi', borderColor: 'fg', borderAlpha: 0.1 },
    plane: 'graphite',
    shadow: '#000000',
    keyword: light.keyword ?? 'color',
    block: { fill: 'facet', ink: 'fg' },
    // Decision of 21/12/2026 (docs/planos/identidade-animacao-lotus.md, "Texto cinético e legenda").
    caption: { problem: { fill: 'accentHi', ink: 'bg' }, solution: { fill: light.solution ?? 'accent', ink: 'fg' } },
    texture: { color: 'fg', alpha: light.texture },
    glow: { color: 'accent', alpha: light.glow },
    topLight: light.topLight ?? 0,
    logo: 'color',
  };
}

/**
 * A light ground (docs/planos/identidade-animacao-lotus.md, "Ambientes"): black ink, white cards, no glow. What
 * changes from one brand to another comes in `own`.
 */
export function lightSurface(own: Pick<BrandSurface, 'ground' | 'plane' | 'shadow'> & Partial<BrandSurface>): BrandSurface {
  return {
    ink: '#0A0A0A',
    inkSoft: 'gray600',
    accent: 'accent',
    outline: 'accent',
    track: 'muted',
    card: { fill: '#FFFFFF', ink: '#0A0A0A', inkSoft: 'gray600', accent: 'accent', borderColor: '#0A0A0A', borderAlpha: 0.12 },
    keyword: 'color',
    block: { fill: '#0A0A0A', ink: '#FFFFFF' },
    caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: 'accent', ink: '#FFFFFF' } },
    texture: { color: '#0A0A0A', alpha: 0.05 },
    glow: { color: '#FFFFFF', alpha: 0 },
    topLight: 0,
    logo: 'color',
    ...own,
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
    card: { ...surface.card, fill: hex(surface.card.fill), ink: hex(surface.card.ink), inkSoft: hex(surface.card.inkSoft), accent: hex(surface.card.accent), borderColor: hex(surface.card.borderColor) },
    plane: hex(surface.plane),
    shadow: hex(surface.shadow),
    block: { fill: hex(surface.block.fill), ink: hex(surface.block.ink) },
    caption: { problem: pair(surface.caption.problem), solution: pair(surface.caption.solution) },
    texture: { ...surface.texture, color: hex(surface.texture.color) },
    glow: { ...surface.glow, color: hex(surface.glow.color) },
  };
  const { ground, ink, inkSoft, track, plane, accent } = resolved;
  const roles: Record<(typeof NEUTRALS)[number], string> = { bg: ground, fg: ink, lightGray: inkSoft, muted: inkSoft, gray600: track, graphite: plane, accentHi: accent };
  const tokens = Object.fromEntries(NEUTRALS.map((token) => [token, name === 'dark' ? hex(token) : roles[token]]));
  return { ...resolved, name, tokens };
}
