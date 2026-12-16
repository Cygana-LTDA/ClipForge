/**
 * Looks of the rig: outfit, hair and accessories of a character.
 *
 * Color rule (brand kit, references/new-template.md §4): clothes, props and
 * lights use BRAND TOKENS (graphite, gray600, lightGray, muted, accent…), so a
 * character drawn with the Lotus kit wears the kit's black/graphite/red. Skin
 * and hair are not brand colors (no kit defines a skin tone): they are hex
 * values of this preset table, which is data, not component code. A preset is
 * part of the pixels of the revisions that name it — change a value only with a
 * new element/template version.
 */

export const HAIR_STYLES = ['short', 'crop', 'side', 'bun', 'long', 'curly', 'bald'] as const;
export type HairStyle = (typeof HAIR_STYLES)[number];

export const OUTFITS = ['shirt', 'polo', 'hoodie', 'apron', 'tee', 'jacket'] as const;
export type Outfit = (typeof OUTFITS)[number];

export const EXTRAS = ['glasses', 'headset', 'cap', 'beard', 'mustache', 'toolbelt', 'lanyard', 'badge', 'watch'] as const;
export type Extra = (typeof EXTRAS)[number];

export interface Look {
  /** Skin tone (#RRGGBB, preset table below). */
  skin: string;
  /** Hair color (#RRGGBB). */
  hair: string;
  hairStyle: HairStyle;
  outfit: Outfit;
  /** Shirt / hoodie / tee color: brand token or #RRGGBB. */
  top: string;
  /** Detail of the outfit (apron, collar, hood lining, cap): brand token or #RRGGBB. */
  detail: string;
  /** Trousers or skirt. */
  bottom: string;
  shoes: string;
  sleeves: 'short' | 'long';
  extras: readonly Extra[];
  /** Width factor of the body (0.9 slim … 1.15 broad). */
  build: number;
}

/** Skin tones of the presets (not brand colors; see the file comment). */
export const SKIN = {
  light: '#EDC3A0',
  fair: '#E0A97E',
  tan: '#C58B5F',
  brown: '#8F5B3A',
  deep: '#5E3B27',
} as const;

/** Hair colors of the presets. */
export const HAIR = {
  black: '#16120F',
  brown: '#3A271B',
  auburn: '#5A2E1F',
  gray: '#8C8C8C',
  blond: '#B98A4E',
} as const;

/**
 * Named looks. The four cast members of the first story (shop owner and the
 * three suppliers of «Empurra-empurra») plus customers. Each one reads by
 * silhouette first (cap, hood, apron, toolbelt), then by color.
 */
export const LOOK_PRESETS = {
  /** Shop owner at the till: white shirt, Lotus-red apron (the one we side with). */
  owner: { skin: SKIN.tan, hair: HAIR.black, hairStyle: 'short', outfit: 'apron', top: 'lightGray', detail: 'accent', bottom: 'graphite', shoes: 'bg', sleeves: 'short', extras: ['badge'], build: 1.06 },
  /** Internet provider: field polo, cap and headset. */
  isp: { skin: SKIN.fair, hair: HAIR.brown, hairStyle: 'crop', outfit: 'polo', top: 'gray600', detail: 'lightGray', bottom: 'graphite', shoes: 'bg', sleeves: 'short', extras: ['cap', 'headset'], build: 1.0 },
  /** Software vendor: hoodie, glasses, lanyard. */
  dev: { skin: SKIN.brown, hair: HAIR.black, hairStyle: 'curly', outfit: 'hoodie', top: 'graphite', detail: 'muted', bottom: 'gray600', shoes: 'lightGray', sleeves: 'long', extras: ['glasses', 'lanyard'], build: 0.96 },
  /** Computer technician: work shirt, toolbelt, mustache. */
  tech: { skin: SKIN.light, hair: HAIR.gray, hairStyle: 'side', outfit: 'shirt', top: 'muted', detail: 'graphite', bottom: 'graphite', shoes: 'bg', sleeves: 'short', extras: ['toolbelt', 'mustache'], build: 1.12 },
  customerA: { skin: SKIN.deep, hair: HAIR.black, hairStyle: 'bun', outfit: 'jacket', top: 'gray600', detail: 'lightGray', bottom: 'graphite', shoes: 'bg', sleeves: 'long', extras: ['watch'], build: 0.94 },
  customerB: { skin: SKIN.light, hair: HAIR.blond, hairStyle: 'long', outfit: 'tee', top: 'lightGray', detail: 'muted', bottom: 'gray600', shoes: 'graphite', sleeves: 'short', extras: [], build: 0.92 },
  customerC: { skin: SKIN.fair, hair: HAIR.auburn, hairStyle: 'short', outfit: 'shirt', top: 'graphite', detail: 'gray600', bottom: 'muted', shoes: 'bg', sleeves: 'long', extras: ['beard', 'watch'], build: 1.05 },
  customerD: { skin: SKIN.tan, hair: HAIR.brown, hairStyle: 'side', outfit: 'hoodie', top: 'muted', detail: 'graphite', bottom: 'graphite', shoes: 'lightGray', sleeves: 'long', extras: [], build: 1.0 },
  customerE: { skin: SKIN.brown, hair: HAIR.gray, hairStyle: 'bald', outfit: 'polo', top: 'gray600', detail: 'muted', bottom: 'graphite', shoes: 'bg', sleeves: 'short', extras: ['glasses', 'mustache'], build: 1.1 },
} as const satisfies Record<string, Look>;

export type LookPreset = keyof typeof LOOK_PRESETS;
export const LOOK_PRESET_NAMES = Object.keys(LOOK_PRESETS) as LookPreset[];

/** The customer looks, in the order a queue uses them (cycled). */
export const CUSTOMER_LOOKS: readonly LookPreset[] = ['customerA', 'customerB', 'customerC', 'customerD', 'customerE'];

export function lookOf(name: LookPreset): Look {
  return LOOK_PRESETS[name];
}
