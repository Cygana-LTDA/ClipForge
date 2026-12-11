/**
 * Deterministic number and axis formatting for data elements.
 *
 * Why not Intl/toLocaleString: their output depends on the ICU data shipped
 * with each Chromium/Node build and on the machine locale, so the same frame
 * could render "1,6 mi" on one machine and "1.6M" on another. Everything here
 * uses only Number.prototype.toFixed, which ECMAScript defines exactly (the
 * decimal expansion of the double), so every engine gives the same string.
 *
 * Changing any rule below changes the frames of existing revisions of every
 * template that uses it (needs a new template/element version).
 */

export type NumberLocale = 'en' | 'pt-BR';
export type Notation = 'plain' | 'compact';
/** Fixed decimals, or `auto` (by magnitude, see autoDecimals). */
export type Decimals = 'auto' | 0 | 1 | 2 | 3;

export interface NumberFormat {
  locale: NumberLocale;
  notation: Notation;
  decimals: Decimals;
  /** Written before the number, after the sign ("$", "R$"). */
  prefix?: string;
  /** Written after the number (and after the compact suffix): "km²", "YEARS", "%". */
  unit?: string;
}

const SEPARATORS: Record<NumberLocale, { group: string; decimal: string }> = {
  en: { group: ',', decimal: '.' },
  'pt-BR': { group: '.', decimal: ',' },
};

/** Compact suffixes from the largest down. pt-BR uses the short words of Brazilian press ("1,6 mi"). */
const COMPACT: Record<NumberLocale, readonly (readonly [number, string])[]> = {
  en: [
    [1e12, 'T'],
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'K'],
  ],
  'pt-BR': [
    [1e12, ' tri'],
    [1e9, ' bi'],
    [1e6, ' mi'],
    [1e3, ' mil'],
  ],
};

/**
 * Decimals chosen by magnitude (of the number as written, after the compact
 * division): exactly 0 → 0 ("0"), below 1 → 2 ("0.42"), below 100 → 1
 * ("1.6M", "29.0"), else 0 ("157M", "1,204"). The rule is by magnitude so a
 * counter keeps a stable width for most of its run.
 */
export function autoDecimals(magnitude: number): 0 | 1 | 2 {
  if (magnitude === 0) return 0;
  if (magnitude < 1) return 2;
  if (magnitude < 100) return 1;
  return 0;
}

function groupDigits(integer: string, separator: string): string {
  if (integer.length <= 3) return integer;
  let out = '';
  for (let i = 0; i < integer.length; i++) {
    if (i > 0 && (integer.length - i) % 3 === 0) out += separator;
    out += integer[i];
  }
  return out;
}

/** abs.toFixed(decimals) with the locale separators; groups the integer part. */
function fixed(abs: number, decimals: number, locale: NumberLocale, group: boolean): string {
  const text = abs.toFixed(decimals);
  const [integer, fraction] = text.split('.');
  const sep = SEPARATORS[locale];
  const head = group ? groupDigits(integer, sep.group) : integer;
  return fraction === undefined ? head : `${head}${sep.decimal}${fraction}`;
}

/**
 * Decimals for `scaled`. With `auto`, the magnitude is taken after rounding,
 * so 99.96 reads "100" (not "100.0") and 0.996 reads "1.0" (not "1.00").
 */
function decimalsFor(decimals: Decimals, scaled: number): number {
  if (decimals !== 'auto') return decimals;
  const first = autoDecimals(scaled);
  const second = autoDecimals(Number(scaled.toFixed(first)));
  return Math.min(first, second);
}

/** Number part without sign, prefix or unit: "1.6M", "157", "1,204.5". */
function body(abs: number, format: NumberFormat): string {
  if (format.notation === 'plain') return fixed(abs, decimalsFor(format.decimals, abs), format.locale, true);
  const scales = COMPACT[format.locale];
  // index into scales; -1 means "below 1000, no suffix".
  let index = scales.findIndex(([size]) => abs >= size);
  for (;;) {
    const size = index >= 0 ? scales[index][0] : 1;
    const scaled = abs / size;
    const decimals = decimalsFor(format.decimals, scaled);
    const larger = index < 0 ? scales.length - 1 : index - 1;
    // Promote when rounding reaches 1000 of the unit: "999.96K" must read
    // "1.0M", never "1000.0K". The largest unit (T) just keeps growing.
    if (larger >= 0 && Number(scaled.toFixed(decimals)) >= 1000) {
      index = larger;
      continue;
    }
    return fixed(scaled, decimals, format.locale, true) + (index >= 0 ? scales[index][1] : '');
  }
}

/**
 * Formats a value for display. Examples (en): 157_000_000 compact → "157M";
 * 1_600_000 compact + unit "km²" → "1.6M km²"; 29 plain decimals 1 + unit
 * "YEARS" → "29.0 YEARS"; -0.004 → "0.00" (no negative zero).
 * A unit starting with "%" is glued to the number; others get a space.
 * Throws on a non-finite value: data was validated, so it is a bug upstream.
 */
export function formatNumber(value: number, format: NumberFormat): string {
  if (!Number.isFinite(value)) throw new RangeError(`formatNumber: valor não finito (${value})`);
  const text = body(Math.abs(value), format);
  // A value that rounds to zero is written without sign.
  const negative = value < 0 && /[1-9]/.test(text);
  const unit = format.unit ? (format.unit.startsWith('%') ? format.unit : ` ${format.unit}`) : '';
  return `${negative ? '-' : ''}${format.prefix ?? ''}${text}${unit}`;
}

export type XFormat = 'year' | 'number';

/**
 * Formats an x value (time axis). `year` writes integer years; negative years
 * are written as era years ("500 BC" / "500 a.C."). `number` uses the plain
 * number format with automatic decimals.
 */
export function formatX(x: number, kind: XFormat, locale: NumberLocale): string {
  if (!Number.isFinite(x)) throw new RangeError(`formatX: valor não finito (${x})`);
  if (kind === 'number') return formatNumber(x, { locale, notation: 'plain', decimals: 'auto' });
  const year = Math.floor(x);
  if (year < 0) return `${-year} ${locale === 'pt-BR' ? 'a.C.' : 'BC'}`;
  return String(year);
}
