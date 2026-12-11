import { pixel } from './pixel.ts';
import type { Brand } from './types.ts';

export type { Brand, BrandFont, BrandMotion } from './types.ts';
export { pixel } from './pixel.ts';

/**
 * Every brand the package ships. A new brand goes here; `npm run build:manifest`
 * publishes it (and checks its font files' SHA-256).
 */
export const brands: readonly Brand[] = [pixel];

export function findBrand(id: string): Brand | undefined {
  return brands.find((brand) => brand.id === id);
}
