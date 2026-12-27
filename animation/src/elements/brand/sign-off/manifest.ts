import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';

export const SIGN_OFF_LOGOS = ['primary', 'symbol'] as const;

/**
 * `brand.sign-off` v1: the end of a piece. The approved vector logo of the document's brand is on
 * screen, still, from frame 0 (a hard cut); the slogan and the site come after it with the brand's
 * gesture. There is no color, opacity, rotation or effect prop for the logo on purpose: the manuals
 * forbid them (docs/planos/identidade-animacao-lotus.md, "Logotipo").
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const signOffEntry = defineEntry({
  id: 'brand.sign-off',
  version: 1,
  name: 'Assinatura da marca',
  description: 'Fecho da peça: logotipo aprovado da marca do documento, parado e em corte seco, com frase e site entrando depois. Falha se a marca não tiver logotipo em vetor no kit.',
  category: 'cta',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 20, maxFrames: 180 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    logo: { type: 'enum', required: false, default: 'primary', values: [...SIGN_OFF_LOGOS], label: 'Versão do logotipo' },
    slogan: { type: 'text', required: false, maxChars: 60, maxLines: 2, label: 'Assinatura' },
    site: { type: 'text', required: false, maxChars: 32, maxLines: 1, label: 'Site' },
    y: { type: 'integer', required: false, default: 800, min: 420, max: 1100, label: 'Centro do logotipo (px)' },
  },
  formats: {
    horizontal: {
      // The end screen of a long video stays longer.
      durationRule: { kind: 'range', minFrames: 20, maxFrames: 600 },
      props: { y: { default: 480, min: 240, max: 840 } },
    },
  },
});

export interface SignOffProps {
  logo: (typeof SIGN_OFF_LOGOS)[number];
  slogan?: string;
  site?: string;
  y: number;
}
