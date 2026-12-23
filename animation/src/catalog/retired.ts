/**
 * What the user withdrew from the catalog, and what to use in its place. A saved document that names it is refused with
 * this message and never redrawn as something else. C# has the same lists (AnimationRetired); the shared fixtures
 * `documents/invalid/retired-*` compare both, message included.
 */
const PIXEL_PERSON = 'character.client com who "pixel-person"';

const ENTRIES: Readonly<Record<string, readonly [on: string, use: string]>> = {
  'cast.counter': ['21/12/2026', 'scene.reception-counter'],
  'character.person': ['21/12/2026', PIXEL_PERSON],
  'character.team': ['23/12/2026', PIXEL_PERSON],
  'character.eye': ['23/12/2026', PIXEL_PERSON],
};
/** By element: values of one of its props. */
const VALUES: Readonly<Record<string, ReadonlySet<string>>> = {
  'character.client': new Set(['gecko', 'pen-sketch', 'armadillo', 'multimeter', 'fuzzy', 'anteater', 'penguin']),
};

export function retiredEntry(id: string): string | undefined {
  const known = Object.hasOwn(ENTRIES, id) ? ENTRIES[id] : undefined;
  return known && `"${id}" foi retirado do catálogo em ${known[0]} e não volta com outro desenho. Use ${known[1]}.`;
}

export function retiredValue(id: string, value: string): string | undefined {
  if (!Object.hasOwn(VALUES, id) || !VALUES[id].has(value)) return undefined;
  return `O personagem "${value}" foi retirado de ${id} em 23/12/2026 e não volta com outro desenho. Use ${PIXEL_PERSON}.`;
}
