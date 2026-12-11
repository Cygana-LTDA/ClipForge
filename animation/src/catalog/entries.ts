/**
 * Manifest entries of every template and element in the package (no JSX, so
 * the Node build script and tests import this file directly).
 *
 * Adding a template or element: declare its entry in a `manifest.ts` next to
 * the component, list it here AND register the component in
 * `catalog/components.ts`. A test fails if the two lists diverge.
 */
import type { CatalogEntry } from '../manifest/types.ts';
import { solidEntry } from '../elements/basic/solid/manifest.ts';
import { textEntry } from '../elements/basic/text/manifest.ts';
import { titleCardEntry } from '../templates/basic/title-card/manifest.ts';

export const templateEntries: readonly CatalogEntry[] = [titleCardEntry];

export const elementEntries: readonly CatalogEntry[] = [solidEntry, textEntry];
