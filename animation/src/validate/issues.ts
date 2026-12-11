/**
 * Issue format shared by the document and manifest validators
 * (docs/index.html#animacao-validacao). Codes are stable API: agents and the C#
 * validator match on them, so never rename one without changing the spec, the
 * fixtures and both validators together.
 */

export type Severity = 'error' | 'warning';

export interface ValidationIssue {
  severity: Severity;
  code: string;
  /** JSON Pointer (RFC 6901) into the document as written; "" is the root. */
  path: string;
  /** Human message in Portuguese. */
  message: string;
  expected?: unknown;
  actual?: unknown;
  hint?: string;
}

export class IssueList {
  readonly items: ValidationIssue[] = [];

  error(code: string, path: string, message: string, extra: Partial<Pick<ValidationIssue, 'expected' | 'actual' | 'hint'>> = {}): void {
    this.items.push({ severity: 'error', code, path, message, ...extra });
  }

  warning(code: string, path: string, message: string, extra: Partial<Pick<ValidationIssue, 'expected' | 'actual' | 'hint'>> = {}): void {
    this.items.push({ severity: 'warning', code, path, message, ...extra });
  }

  get errorCount(): number {
    return this.items.filter((issue) => issue.severity === 'error').length;
  }
}

// Formats shared by both validators. They are deliberately ASCII-only regular
// expressions so C# and JavaScript agree on every input.
export const UUID_PATTERN = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
export const NIL_UUID = '00000000-0000-0000-0000-000000000000';
export const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const ENTRY_ID_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)*$/;
export const TOKEN_PATTERN = /^[a-zA-Z][a-zA-Z0-9]*(?:\.[a-zA-Z0-9-]+)*$/;
export const HEX_COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/;
export const SHA256_PATTERN = /^[0-9a-f]{64}$/;
export const PROP_NAME_PATTERN = /^[a-z][a-zA-Z0-9]{0,47}$/;
export const SEMVER_PATTERN =
  /^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$/;
// Absolute http(s) URL with a host and no whitespace anywhere.
export const HTTP_URL_PATTERN = /^[hH][tT][tT][pP][sS]?:\/\/[^\s/?#]+(?:[/?#]\S*)?$/;
export const DATE_PATTERN = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;

export function isUuid(value: string): boolean {
  return UUID_PATTERN.test(value) && value !== NIL_UUID;
}

export function sameUuid(a: string, b: string): boolean {
  return a.toLowerCase() === b.toLowerCase();
}

/** YYYY-MM-DD that names a real calendar day (Gregorian, years 0001-9999). */
export function isCalendarDate(value: string): boolean {
  const match = DATE_PATTERN.exec(value);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (year < 1 || month < 1 || month > 12 || day < 1) return false;
  const leap = (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1];
  return day <= days;
}

/** Length in Unicode code points (an emoji counts as 1, as the spec requires). */
export function codePointLength(value: string): number {
  let count = 0;
  for (const _ of value) count++;
  return count;
}

/** True when the string has a control character (category Cc) other than \n. */
export function hasForbiddenControl(value: string): boolean {
  for (let i = 0; i < value.length; i++) {
    const c = value.charCodeAt(i);
    if (c === 0x0a) continue;
    if (c <= 0x1f || (c >= 0x7f && c <= 0x9f)) return true;
  }
  return false;
}
