import { atomx } from './atomx.ts';
import { cygana } from './cygana.ts';
import { irisac } from './irisac.ts';
import { lotus } from './lotus.ts';
import { pixel } from './pixel.ts';
import { shivaLabs } from './shiva-labs.ts';
import type { Brand } from './types.ts';

export type { Brand, BrandFont, BrandGesture, BrandLook, BrandMotion } from './types.ts';
export { pixel } from './pixel.ts';
export { lotus } from './lotus.ts';

/**
 * Every brand the package ships. A new brand goes here; `npm run build:manifest`
 * publishes it (and checks its font files' SHA-256).
 */
export const brands: readonly Brand[] = [pixel, lotus, cygana, atomx, shivaLabs, irisac];

export function findBrand(id: string): Brand | undefined {
  return brands.find((brand) => brand.id === id);
}
