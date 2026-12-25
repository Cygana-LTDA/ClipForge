/**
 * Types of `clipforge.animation-manifest` v2 (docs/index.html#animacao-manifesto). v1 is the same without
 * `CatalogEntry.formats`, and stays readable.
 *
 * The manifest describes code that already exists in this package: templates
 * and elements are React components reviewed in Git, and the manifest only
 * declares their props, duration rule and constraints so the C# Core and the
 * TypeScript validator can check documents without running any component.
 */

import type { FrameFormatName } from '../frame-formats.ts';

export const MANIFEST_CONTRACT = 'clipforge.animation-manifest';
export const MANIFEST_VERSION = 2;
export const MANIFEST_VERSIONS: readonly number[] = [1, MANIFEST_VERSION];

export type TextPropSchema = {
  type: 'text';
  maxChars: number;
  maxLines: number;
  minChars?: number;
};

export type RichTextPropSchema = {
  type: 'richText';
  maxChars: number;
  maxLines: number;
  minChars?: number;
  maxKeywords?: number;
};

export type NumberPropSchema = { type: 'number'; min: number; max: number };
export type IntegerPropSchema = { type: 'integer'; min: number; max: number };
export type BooleanPropSchema = { type: 'boolean' };
/** `brandSurface`: the value names a surface, so it must be one the brand of the document has (`ManifestBrand.surfaces`). */
export type EnumPropSchema = { type: 'enum'; values: string[]; brandSurface?: boolean };
export type ColorPropSchema = { type: 'color' };
export type AssetKind = 'image' | 'video' | 'audio' | 'lottie';
export type AssetPropSchema = { type: 'asset'; kinds: AssetKind[] };
export type DataRefPropSchema = { type: 'dataRef' };
/** Id of another layer of the same scene, drawn inside this one (runtime/hosted-layers.tsx). */
export type LayerRefPropSchema = { type: 'layerRef' };
/** Animated value: fixed or points in time (time/track.ts). `min` and `max` bound every value it reaches, curves included. `along` names the `path` prop beside
 * it that the value walks: its points may then say `node` (time/path.ts). */
export type TrackPropSchema = { type: 'track'; min: number; max: number; along?: string };
/** A line drawn by nodes, in pixels of the document (time/path.ts). */
export type PathPropSchema = { type: 'path' };
/** A drawing repeated by a rule (time/pattern.ts). */
export type PatternPropSchema = { type: 'pattern' };
export type ListPropSchema = { type: 'list'; of: ItemSchema; min: number; max: number };
export type ObjectPropSchema = { type: 'object'; fields: Record<string, PropSchema> };

/** Schema of a value, without the per-prop `required`/`default` (used by `list.of`). */
export type ItemSchema = (
  | TextPropSchema
  | RichTextPropSchema
  | NumberPropSchema
  | IntegerPropSchema
  | BooleanPropSchema
  | EnumPropSchema
  | ColorPropSchema
  | AssetPropSchema
  | DataRefPropSchema
  | LayerRefPropSchema
  | TrackPropSchema
  | PathPropSchema
  | PatternPropSchema
  | ListPropSchema
  | ObjectPropSchema
) & { label?: string; description?: string };

export type PropType = ItemSchema['type'];

export const PROP_TYPES: readonly PropType[] = [
  'text',
  'richText',
  'number',
  'integer',
  'boolean',
  'enum',
  'color',
  'asset',
  'dataRef',
  'layerRef',
  'track',
  'path',
  'pattern',
  'list',
  'object',
];

/** A prop: an item schema plus `required` (mandatory boolean) and an optional default. */
export type PropSchema = ItemSchema & { required: boolean; default?: unknown };

export type DurationRule =
  | { kind: 'fixed'; frames: number }
  | { kind: 'range'; minFrames: number; maxFrames: number }
  | { kind: 'perItem'; itemsProp: string; minFramesPerItem: number; maxFramesPerItem: number }
  | { kind: 'fromWords' };

export interface Constraints {
  sizes: { width: number; height: number }[];
  /** Accepts the overlay (alpha) mode. Not checked by document v1. */
  alpha: boolean;
  /** Needs a GPU to render correctly. Not checked by document v1. */
  requiresGpu: boolean;
  /**
   * Draws with perspective (`matrix3d`, `perspective`, `rotateX/Y`, `preserve-3d`). The render gives each scene that has
   * one its own page, which is what makes its frames repeat on the GPU (docs/index.html#animacao-determinismo). Absent
   * means false. tests/perspective.test.ts checks it against the code.
   */
  perspective?: boolean;
}

/**
 * What an entry changes of itself in one format (manifest/entry-formats.ts). A prop brings only the measures, the default
 * or the description that differ: `{ x: { default: 960, max: 1920 } }`.
 */
export interface EntryFormat {
  durationRule?: DurationRule;
  props?: Record<string, PropChange>;
}
export interface PropChange {
  default?: unknown;
  description?: string;
  min?: number;
  max?: number;
  minChars?: number;
  maxChars?: number;
  maxLines?: number;
  maxKeywords?: number;
  values?: string[];
  kinds?: AssetKind[];
  of?: PropChange;
  fields?: Record<string, PropChange>;
}

/** Manifest entry of a template or an element. */
export interface CatalogEntry {
  id: string;
  version: number;
  name: string;
  description: string;
  category: string;
  /**
   * Who it was made for: a brand of `brands`, the `lotus` channel, or `livre` when any channel uses it with its own kit.
   * Only the library reads it (docs/index.html#biblioteca). Absent when nobody has said: never guess one.
   */
  owner?: string;
  durationRule: DurationRule;
  constraints: Constraints;
  props: Record<string, PropSchema>;
  /** Only for a format whose size is in `constraints.sizes`. Absent: the entry has the same measures in every size it takes. */
  formats?: Partial<Record<Exclude<FrameFormatName, 'vertical'>, EntryFormat>>;
}

export interface ManifestBrandFont {
  token: string;
  family: string;
  /** Path relative to the repository root, with `/` separators. */
  file: string;
  /** Lowercase hex SHA-256 of the font file bytes. */
  sha256: string;
  weight: { min: number; max: number };
  style: 'normal' | 'italic';
}

export interface ManifestBrand {
  id: string;
  name: string;
  /** Token -> #RRGGBB. Every brand has at least bg, fg, accent and muted. */
  colors: Record<string, string>;
  fonts: ManifestBrandFont[];
  /** Names of the surfaces of the kit. Absent in a manifest from before the field: a surface is then not checked. */
  surfaces?: string[];
}

export interface AnimationManifest {
  contract: typeof MANIFEST_CONTRACT;
  /** 1 only in a file from before `formats`; the build writes 2. */
  version: number;
  package: { name: string; version: string };
  runtime: { contractVersion: number };
  brands: ManifestBrand[];
  templates: CatalogEntry[];
  elements: CatalogEntry[];
}

/** Color tokens every brand must define; also the only tokens a manifest default may use. */
export const BASE_COLOR_TOKENS = ['bg', 'fg', 'accent', 'muted'] as const;
/** Font tokens every brand must define. */
export const BASE_FONT_TOKENS = ['display', 'body'] as const;

export function entryKey(id: string, version: number): string {
  return `${id}@${version}`;
}
