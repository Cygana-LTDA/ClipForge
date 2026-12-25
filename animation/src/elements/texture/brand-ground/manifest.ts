import { brands } from '../../../brand/index.ts';
import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import type { GlowCorner, GroundPattern, SurfaceName } from '../../../brand/types.ts';

/** `brand` follows the kit; the others are the keys of patterns.ts. A new texture needs `version: 2`. */
export const GROUND_PATTERNS: readonly ('brand' | GroundPattern)[] = ['brand', 'grid', 'paths', 'curves', 'desk', 'bench', 'none'];
/** Every ground some kit has: a new one in a kit is offered here by itself. */
export const GROUND_SURFACES: readonly SurfaceName[] = [...new Set(['dark', 'light', 'accent', ...brands.flatMap((brand) => Object.keys(brand.surfaces))])];
export const GROUND_CORNERS: readonly ('brand' | 'none' | GlowCorner)[] = ['brand', 'top-left', 'top-right', 'bottom-left', 'bottom-right', 'none'];

/**
 * `texture.brand-ground` v1: the ground of every scene of the brands: a surface of the kit with the
 * manual's texture and a soft radial glow in one corner. It tells the other layers which surface they are on. It replaces the background PNG. The glow is a gradient, never a
 * blur nor stacked circles.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const brandGroundEntry = defineEntry({
  id: 'texture.brand-ground',
  version: 1,
  name: 'Fundo da marca',
  description: 'Fundo da marca na superfície pedida: grade de 72 px, trajetos de linha (AtomX), curvas (IRISAC), mesa vista de cima (Pixel) ou bancada em diagonal (Shiva Labs), com brilho suave num canto nas escuras.',
  category: 'texture',
  owner: 'lotus',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    surface: { type: 'enum', required: false, default: 'dark', values: [...GROUND_SURFACES], brandSurface: true, label: 'Superfície', description: 'Fundo do kit em que a cena inteira é desenhada: texto, cards, linhas e logotipo das outras camadas seguem as cores dela. `dark` existe em toda marca; a que o kit não tem é recusada.' },
    pattern: { type: 'enum', required: false, default: 'brand', values: [...GROUND_PATTERNS], label: 'Textura' },
    glowCorner: { type: 'enum', required: false, default: 'brand', values: [...GROUND_CORNERS], label: 'Canto do brilho', description: 'Ponha o brilho longe do texto.' },
    glowRadius: { type: 'integer', required: false, min: 200, max: 1400, label: 'Raio do brilho (px)', description: 'Sem valor, o da marca.' },
    glowAlpha: { type: 'number', required: false, min: 0, max: 0.3, label: 'Força do brilho', description: 'Sem valor, a da marca.' },
    glowColor: { type: 'color', required: false, label: 'Cor do brilho', description: 'Sem valor, a da marca.' },
    drift: { type: 'integer', required: false, default: 60, min: 0, max: 60, label: 'Deriva (px)', description: 'Quanto o brilho anda para o centro ao longo da camada.' },
    cells: {
      type: 'list',
      required: false,
      min: 0,
      max: 12,
      label: 'Células acesas',
      description: 'Células da grade de 72 px que acendem onde o próximo item vai entrar.',
      of: {
        type: 'object',
        fields: {
          column: { type: 'integer', required: true, min: 0, max: 14, label: 'Coluna' },
          row: { type: 'integer', required: true, min: 0, max: 26, label: 'Linha' },
          at: { type: 'integer', required: false, default: 0, min: 0, max: 5399, label: 'Quadro em que acende' },
        },
      },
    },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      // 26 whole cells between the edges of the text area and 15 rows (logic.ts, GRID_LEFT).
      props: { cells: { of: { fields: { column: { max: 25 }, row: { max: 14 }, at: { max: 35_999 } } } } },
    },
  },
});

export interface BrandGroundProps {
  surface: SurfaceName;
  pattern: 'brand' | GroundPattern;
  glowCorner: 'brand' | 'none' | GlowCorner;
  glowRadius?: number;
  glowAlpha?: number;
  glowColor?: string;
  drift: number;
  cells?: { column: number; row: number; at: number }[];
}
