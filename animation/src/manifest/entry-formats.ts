/**
 * What an entry of the catalogue changes in a format other than the vertical (`CatalogEntry.formats`, manifest v2,
 * docs/index.html#animacao-manifesto). The base of the entry is the vertical and stays as it was; here goes only what
 * the arrangement of the other screen needs different. AnimationManifestParser.cs does the same merge.
 */

import type { FrameFormatName } from '../frame-formats.ts';
import type { CatalogEntry, PropSchema } from './types.ts';

type Plain = Record<string, unknown>;

const isObject = (value: unknown): value is Plain => typeof value === 'object' && value !== null && !Array.isArray(value);

/** The type, the obligation and the name of a prop are the same in every format: only its measures and its default change. */
export const FIXED_PROP_KEYS = ['type', 'required', 'label'];

/** The schema of a prop with the changes over it. `of` and `fields` go one level down; any other key replaces the base one. */
export function mergeProp(base: Plain, change: Plain): Plain {
  const out: Plain = { ...base, ...change };
  if (isObject(base.of) && isObject(change.of)) out.of = mergeProp(base.of, change.of);
  if (isObject(base.fields) && isObject(change.fields)) out.fields = mergeProps(base.fields, change.fields);
  return out;
}

/** The order of the props is the one of the base: it is the order of the form in the Studio. */
export function mergeProps(base: Plain, changes: Plain): Plain {
  const out: Plain = { ...base };
  for (const [name, change] of Object.entries(changes)) {
    const own = base[name];
    out[name] = isObject(own) && isObject(change) ? mergeProp(own, change) : change;
  }
  return out;
}

/** The entry as a document of this format sees it. The same object when nothing changes, so the vertical costs nothing. */
export function entryForFormat(entry: CatalogEntry, format: FrameFormatName): CatalogEntry {
  const own = format === 'vertical' ? undefined : entry.formats?.[format];
  if (!own) return entry;
  return {
    ...entry,
    durationRule: own.durationRule ?? entry.durationRule,
    props: own.props ? (mergeProps(entry.props, own.props) as Record<string, PropSchema>) : entry.props,
  };
}
