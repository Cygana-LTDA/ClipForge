/**
 * Strict JSON reader for versioned contracts.
 *
 * `JSON.parse` cannot be used directly because the contract needs things it
 * hides: repeated keys are an error (JSON.parse keeps the last one silently),
 * numbers that overflow a double are an error (JSON.parse returns Infinity,
 * while .NET refuses them), and every issue needs the JSON Pointer of the node
 * as written. The grammar follows RFC 8259 with no extensions (no comments, no
 * trailing commas), like System.Text.Json's defaults used by the C# validator.
 */

export type JsonNode =
  | { kind: 'object'; entries: [string, JsonNode][]; map: Map<string, JsonNode> }
  | { kind: 'array'; items: JsonNode[] }
  | { kind: 'string'; value: string }
  | { kind: 'number'; value: number; finite: boolean; raw: string }
  | { kind: 'boolean'; value: boolean }
  | { kind: 'null' };

export type JsonObjectNode = Extract<JsonNode, { kind: 'object' }>;
export type JsonArrayNode = Extract<JsonNode, { kind: 'array' }>;

export interface JsonFailure {
  code: 'json.invalid' | 'json.duplicate_key';
  path: string;
  message: string;
}

export type JsonParseResult = { ok: true; root: JsonNode } | { ok: false; error: JsonFailure };

/**
 * Maximum nesting of objects and arrays, the root included: 64 levels are
 * accepted and the 65th fails, exactly like System.Text.Json with MaxDepth = 64
 * (the C# validator's setting). Scalars do not count as a level.
 */
export const MAX_JSON_DEPTH = 64;

/** True when the string has no lone UTF-16 surrogate (String.prototype.isWellFormed, ES2024). */
export function isWellFormedUtf16(value: string): boolean {
  for (let i = 0; i < value.length; i++) {
    const c = value.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const next = value.charCodeAt(i + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return false;
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return false;
    }
  }
  return true;
}

/** Escapes one reference token per RFC 6901. */
export function escapePointerToken(token: string): string {
  return token.replace(/~/g, '~0').replace(/\//g, '~1');
}

export function childPointer(parent: string, token: string | number): string {
  return `${parent}/${typeof token === 'number' ? token : escapePointerToken(token)}`;
}

class ParseError extends Error {
  readonly failure: JsonFailure;
  constructor(failure: JsonFailure) {
    super(failure.message);
    this.failure = failure;
  }
}

const NUMBER_PATTERN = /-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/y;

class Parser {
  private index = 0;
  private readonly text: string;
  /**
   * First duplicate key or lone surrogate, in document order. It is only
   * reported once the whole text parsed: System.Text.Json (C# validator) rejects
   * any syntax error first and only then walks the tree for repeated keys and
   * strings that do not decode, so a syntax error anywhere wins over both.
   */
  private deferred: JsonFailure | null = null;

  constructor(text: string) {
    this.text = text;
  }

  parse(): JsonNode {
    this.skipWhitespace();
    const root = this.parseValue('', 0);
    this.skipWhitespace();
    if (this.index !== this.text.length) this.fail('conteúdo depois do fim do JSON');
    if (this.deferred) throw new ParseError(this.deferred);
    return root;
  }

  private fail(reason: string): never {
    throw new ParseError({
      code: 'json.invalid',
      path: '',
      message: `JSON inválido na posição ${this.index}: ${reason}.`,
    });
  }

  private skipWhitespace(): void {
    const text = this.text;
    while (this.index < text.length) {
      const c = text.charCodeAt(this.index);
      if (c === 0x20 || c === 0x09 || c === 0x0a || c === 0x0d) this.index++;
      else break;
    }
  }

  private defer(failure: JsonFailure): void {
    if (this.deferred === null) this.deferred = failure;
  }

  private parseValue(path: string, depth: number): JsonNode {
    const c = this.text[this.index];
    // depth counts the containers above this value; opening one more at depth
    // 64 would be the 65th level.
    if ((c === '{' || c === '[') && depth >= MAX_JSON_DEPTH) this.fail(`aninhamento acima de ${MAX_JSON_DEPTH} níveis`);
    switch (c) {
      case '{':
        return this.parseObject(path, depth);
      case '[':
        return this.parseArray(path, depth);
      case '"':
        return { kind: 'string', value: this.parseString() };
      case 't':
        return this.parseLiteral('true', { kind: 'boolean', value: true });
      case 'f':
        return this.parseLiteral('false', { kind: 'boolean', value: false });
      case 'n':
        return this.parseLiteral('null', { kind: 'null' });
      default:
        if (c === '-' || (c >= '0' && c <= '9')) return this.parseNumber();
        return this.fail(c === undefined ? 'fim inesperado' : `caractere inesperado ${JSON.stringify(c)}`);
    }
  }

  private parseLiteral(word: string, node: JsonNode): JsonNode {
    if (this.text.startsWith(word, this.index)) {
      this.index += word.length;
      return node;
    }
    return this.fail('literal inválido');
  }

  private parseNumber(): JsonNode {
    NUMBER_PATTERN.lastIndex = this.index;
    const match = NUMBER_PATTERN.exec(this.text);
    if (!match) return this.fail('número inválido');
    const raw = match[0];
    this.index += raw.length;
    const value = Number(raw);
    // A literal like 1e400 is valid JSON grammar but does not fit a double:
    // keep it as a non-finite node so the validator reports number.not_finite
    // at its path (C# TryGetDouble refuses the same input).
    return { kind: 'number', value, finite: Number.isFinite(value), raw };
  }

  private parseString(): string {
    const text = this.text;
    this.index++; // opening quote
    let out = '';
    let chunkStart = this.index;
    while (true) {
      if (this.index >= text.length) this.fail('string sem fim');
      const code = text.charCodeAt(this.index);
      if (code === 0x22) {
        out += text.slice(chunkStart, this.index);
        this.index++;
        // "\ud800" is valid JSON grammar but not a Unicode string: .NET refuses to
        // decode it, so it is json.invalid on both sides (JSON.parse would accept it).
        if (!isWellFormedUtf16(out)) {
          this.defer({ code: 'json.invalid', path: '', message: 'O texto contém uma string com surrogate UTF-16 isolado.' });
        }
        return out;
      }
      if (code < 0x20) this.fail('caractere de controle sem escape dentro de string');
      if (code === 0x5c) {
        out += text.slice(chunkStart, this.index);
        this.index++;
        const escape = text[this.index];
        this.index++;
        switch (escape) {
          case '"':
            out += '"';
            break;
          case '\\':
            out += '\\';
            break;
          case '/':
            out += '/';
            break;
          case 'b':
            out += '\b';
            break;
          case 'f':
            out += '\f';
            break;
          case 'n':
            out += '\n';
            break;
          case 'r':
            out += '\r';
            break;
          case 't':
            out += '\t';
            break;
          case 'u': {
            const hex = text.slice(this.index, this.index + 4);
            if (!/^[0-9a-fA-F]{4}$/.test(hex)) this.fail('escape \\u inválido');
            out += String.fromCharCode(parseInt(hex, 16));
            this.index += 4;
            break;
          }
          default:
            this.fail('escape inválido');
        }
        chunkStart = this.index;
        continue;
      }
      this.index++;
    }
  }

  private parseArray(path: string, depth: number): JsonNode {
    this.index++; // [
    const items: JsonNode[] = [];
    this.skipWhitespace();
    if (this.text[this.index] === ']') {
      this.index++;
      return { kind: 'array', items };
    }
    while (true) {
      this.skipWhitespace();
      items.push(this.parseValue(childPointer(path, items.length), depth + 1));
      this.skipWhitespace();
      const c = this.text[this.index];
      if (c === ',') {
        this.index++;
        continue;
      }
      if (c === ']') {
        this.index++;
        return { kind: 'array', items };
      }
      this.fail('esperado , ou ]');
    }
  }

  private parseObject(path: string, depth: number): JsonNode {
    this.index++; // {
    const entries: [string, JsonNode][] = [];
    const map = new Map<string, JsonNode>();
    this.skipWhitespace();
    if (this.text[this.index] === '}') {
      this.index++;
      return { kind: 'object', entries, map };
    }
    while (true) {
      this.skipWhitespace();
      if (this.text[this.index] !== '"') this.fail('esperada chave entre aspas');
      const key = this.parseString();
      const keyPath = childPointer(path, key);
      if (map.has(key)) {
        this.defer({
          code: 'json.duplicate_key',
          path: keyPath,
          message: `A chave "${key}" aparece mais de uma vez no mesmo objeto.`,
        });
      }
      this.skipWhitespace();
      if (this.text[this.index] !== ':') this.fail('esperado :');
      this.index++;
      this.skipWhitespace();
      const value = this.parseValue(keyPath, depth + 1);
      entries.push([key, value]);
      map.set(key, value);
      this.skipWhitespace();
      const c = this.text[this.index];
      if (c === ',') {
        this.index++;
        continue;
      }
      if (c === '}') {
        this.index++;
        return { kind: 'object', entries, map };
      }
      this.fail('esperado , ou }');
    }
  }
}

/** Parses JSON text (a leading UTF-8 BOM is ignored, as the contract requires). */
export function parseJson(text: string): JsonParseResult {
  const body = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  try {
    return { ok: true, root: new Parser(body).parse() };
  } catch (error) {
    if (error instanceof ParseError) return { ok: false, error: error.failure };
    throw error;
  }
}

/**
 * Decodes bytes as strict UTF-8. Invalid sequences are a `json.invalid` error,
 * never replaced with U+FFFD.
 */
export function decodeUtf8(bytes: Uint8Array): string | null {
  try {
    return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
  } catch {
    return null;
  }
}

/** Plain JS value of a node (non-finite numbers come out as ±Infinity). */
export function toPlain(node: JsonNode): unknown {
  switch (node.kind) {
    case 'object': {
      // Not `out[key] = …`: that would lose a key called "__proto__", which the C# validator reports.
      return Object.fromEntries(node.entries.map(([key, value]) => [key, toPlain(value)]));
    }
    case 'array':
      return node.items.map(toPlain);
    case 'string':
    case 'boolean':
      return node.value;
    case 'number':
      return node.value;
    case 'null':
      return null;
  }
}

/** Builds a node from a plain value (used to validate manifest defaults). */
export function fromPlain(value: unknown): JsonNode {
  if (value === null) return { kind: 'null' };
  if (Array.isArray(value)) return { kind: 'array', items: value.map(fromPlain) };
  switch (typeof value) {
    case 'string':
      return { kind: 'string', value };
    case 'number':
      return { kind: 'number', value, finite: Number.isFinite(value), raw: String(value) };
    case 'boolean':
      return { kind: 'boolean', value };
    case 'object': {
      const entries = Object.entries(value as Record<string, unknown>).map(
        ([key, v]) => [key, fromPlain(v)] as [string, JsonNode],
      );
      return { kind: 'object', entries, map: new Map(entries) };
    }
    default:
      throw new TypeError(`fromPlain: unsupported value of type ${typeof value}`);
  }
}

/** UTF-8 byte length of a string. */
export function utf8Length(text: string): number {
  return new TextEncoder().encode(text).length;
}
