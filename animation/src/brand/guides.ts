import type { BrandGuideSource } from './guide.ts';
import { lotusGuide } from './lotus.guide.ts';
import { pixelGuide } from './pixel.guide.ts';

/**
 * The brand and motion guide of every brand in `brands` (index.ts). A new brand
 * needs its guide here: `npm run build:manifest` fails without it.
 */
export const brandGuideSources: readonly BrandGuideSource[] = [pixelGuide, lotusGuide];
