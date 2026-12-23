/**
 * Syllables that sound in an English word, counted from its letters (pure). No dictionary: the rules below cover the silent
 * «e» and the vowels that do not join, and a short list has the common words that break them.
 */

/** Words whose letters say another number. */
const ODD: Readonly<Record<string, number>> = {
  area: 3, argue: 2, business: 2, businesses: 3, camera: 2, client: 2, clients: 2, colleague: 2, create: 2, created: 3, creates: 2, different: 2, evening: 2, family: 2,
  favorite: 2, hour: 1, hours: 1, idea: 3, ideas: 3, interesting: 3, maybe: 2, poem: 2, queue: 1, quiet: 2, real: 1, really: 2, recipe: 3, reliable: 4, science: 2,
  society: 4, theater: 3, usually: 3, vegetable: 3, wednesday: 2,
};

/** First half of a compound, with an «e» that stays silent inside the word: «some-thing», «home-work». */
const COMPOUND = /^(some|home|fore|there|where|here|one|time|life|safe|face|store|name|note|make|take|more|fire|wire|voice|space|price|side|line|love|base|code|white|house)(?=[^aeiouyrdsn'])/u;
/** «every» and its compounds say two: «ev-ry». */
const EVERY = /^every/u;

const VOWELS = /[aeiouy]+/gu;

function ofPart(word: string): number {
  if (!word) return 0;
  if (Object.hasOwn(ODD, word)) return ODD[word];
  if (EVERY.test(word)) return 2 + ofPart(word.slice(5));
  const first = COMPOUND.exec(word)?.[0];
  if (first) return 1 + ofPart(word.slice(first.length));
  const said = word
    // «queue», «quick»: the u belongs to the q. A y that starts a syllable is a consonant.
    .replace(/qu/gu, 'q')
    .replace(/(?<=[aeiouy].*g)ue(?=s?$)/u, '')
    .replace(/^y|(?<=[aeiou])y(?=[aeiou])/gu, 'j')
    // The silent e: at the end, before a plural s, in -ed and before -ly, -ment, -ful and -less.
    .replace(/(?<=[aeiouy][^aeiouy]+)e(?=(?:ly|ment|ments|ful|less)$)/u, '')
    .replace(/(?<=[aeiouy].*[^aeiouytd])ed$/u, 'd')
    .replace(/(?<=[aeiouy].*(?:[^aeiouyszxcgh]|th|ph|gh))es$/u, (es, at: number, all: string) => (/[^aeiouyr]l$/u.test(all.slice(0, at)) ? es : 's'))
    .replace(/(?<=[aeiouy].*[^aeiouy])e$/u, (e, at: number, all: string) => (/[^aeiouyrl]l$/u.test(all.slice(0, at)) ? e : ''));
  const groups = said.match(VOWELS)?.length ?? 0;
  // Two syllables in one run of vowels: «be-ing», «vide-o», «medi-a», «vari-ous», «actu-al», «reli-a-ble».
  const apart = (said.match(/[aeiouy]ing(?=s?$)|(?<!^)[eu]o(?=s?$)|(?<=[^aeiouytcsg])(?<!ll)i(?:a|o|u)|(?<=[^aeiouyg])u(?:a|ou)/gu) ?? []).length;
  // A consonant alone at the end: «rhyth-m».
  return Math.max(1, groups + apart + (/[^aeiouy](?:sm|thm)s?$/u.test(` ${said}`) ? 1 : 0));
}

/** At least one, so a number or a sign still opens the mouth once. */
export function englishSyllables(text: string): number {
  const word = text.toLowerCase().replace(/’/gu, "'");
  const parts = word.split(/[^\p{L}']+/u).filter(Boolean).map((part) => {
    // «didn't» has one more than «did»; «don't», «you're» and «it's» have none.
    const negative = /^(.*[^aeiour])n't$/u.exec(part);
    if (negative) return ofPart(negative[1].replace(/'/gu, '')) + 1;
    return ofPart(part.replace(/'(?:s|t|re|ve|ll|d|m)$/u, '').replace(/'/gu, ''));
  });
  return Math.max(1, parts.reduce((sum, count) => sum + count, 0));
}
