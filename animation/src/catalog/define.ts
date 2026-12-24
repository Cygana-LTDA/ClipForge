import type { CatalogEntry, PropSchema } from '../manifest/types.ts';

/**
 * Declares the manifest entry of a template or element. Identity function: it
 * exists for type checking and as the single place to grep for declarations.
 *
 * Entries live in a `manifest.ts` file next to the component (no JSX), so the
 * Node build script can import them without a bundler.
 */
export function defineEntry<P extends Record<string, PropSchema>>(entry: CatalogEntry & { props: P }): CatalogEntry & { props: P } {
  return entry;
}

/** The only size of document v1. */
export const VERTICAL_1080 = { width: 1080, height: 1920 } as const;
/** The horizontal of document v2. Declared only by an entry that has its own arrangement for it. */
export const HORIZONTAL_1080 = { width: 1920, height: 1080 } as const;
