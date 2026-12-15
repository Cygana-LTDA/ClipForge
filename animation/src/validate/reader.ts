/**
 * Small helpers that read contract fields from parsed JSON nodes and report the
 * schema.* issues of docs/index.html#animacao-validacao. Each helper returns
 * `undefined` when the field is absent or wrong, so dependent checks can be
 * skipped (a node with the wrong type gets no further checks).
 */

import { childPointer, type JsonNode, type JsonObjectNode } from './json.ts';
import { codePointLength, type IssueList } from './issues.ts';

export interface StringRule {
  required?: boolean;
  minLength?: number;
  maxLength?: number;
  /** Format check, reported as schema.format. */
  format?: (value: string) => boolean;
  formatName?: string;
}

/**
 * Upper bound of integer fields without a contract maximum (indexes, frames,
 * versions): the C# validator reads them as Int32, so anything above is
 * schema.range on both sides.
 */
export const INT32_MAX = 2147483647;

export interface IntegerRule {
  required?: boolean;
  min?: number;
  max?: number;
}

export class Reader {
  readonly issues: IssueList;

  constructor(issues: IssueList) {
    this.issues = issues;
  }

  object(node: JsonNode | undefined, path: string): JsonObjectNode | undefined {
    if (node === undefined) return undefined;
    if (node.kind !== 'object') {
      this.typeError(node, path, 'object');
      return undefined;
    }
    return node;
  }

  array(node: JsonNode | undefined, path: string): Extract<JsonNode, { kind: 'array' }> | undefined {
    if (node === undefined) return undefined;
    if (node.kind !== 'array') {
      this.typeError(node, path, 'array');
      return undefined;
    }
    return node;
  }

  /**
   * Reports a node of the wrong type. Where a number is expected, a literal that
   * overflows a double (1e400) is number.not_finite instead, as in the C#
   * reader: the code is reported only where a number is read, never by a walk
   * over the whole tree, so an overflowing value in an unknown property or in a
   * string field gets only that field's own error.
   */
  typeError(node: JsonNode, path: string, expected: string): void {
    if (node.kind === 'number' && !node.finite && (expected === 'number' || expected === 'integer')) {
      reportNotFinite(node, path, this.issues);
      return;
    }
    this.issues.error('schema.type', path, `Tipo inválido: esperado ${expected}, recebido ${node.kind}.`, {
      expected,
      actual: node.kind,
    });
  }

  /** Reports every key outside `allowed` as schema.unknown_property. */
  closed(node: JsonObjectNode, path: string, allowed: readonly string[]): void {
    for (const [key] of node.entries) {
      if (!allowed.includes(key)) {
        this.issues.error('schema.unknown_property', childPointer(path, key), `A propriedade "${key}" não faz parte do contrato.`, {
          expected: allowed,
        });
      }
    }
  }

  required(node: JsonObjectNode, key: string, path: string): JsonNode | undefined {
    const value = node.map.get(key);
    if (value === undefined) {
      this.issues.error('schema.required', childPointer(path, key), `O campo obrigatório "${key}" está ausente.`);
    }
    return value;
  }

  string(node: JsonObjectNode, key: string, path: string, rule: StringRule = {}): string | undefined {
    const value = rule.required ? this.required(node, key, path) : node.map.get(key);
    if (value === undefined) return undefined;
    const fieldPath = childPointer(path, key);
    if (value.kind !== 'string') {
      this.typeError(value, fieldPath, 'string');
      return undefined;
    }
    const length = codePointLength(value.value);
    const min = rule.minLength ?? 0;
    if (length < min || (rule.maxLength !== undefined && length > rule.maxLength)) {
      this.issues.error(
        'schema.string_length',
        fieldPath,
        `O texto tem ${length} caracteres; o aceito é ${min}…${rule.maxLength ?? '∞'}.`,
        { expected: { min, max: rule.maxLength ?? null }, actual: length },
      );
      return undefined;
    }
    if (rule.format && !rule.format(value.value)) {
      this.issues.error('schema.format', fieldPath, `Formato inválido${rule.formatName ? ` (esperado ${rule.formatName})` : ''}.`, {
        expected: rule.formatName,
        actual: value.value,
      });
      return undefined;
    }
    return value.value;
  }

  /** Integer by value (90.0 is accepted as 90). Non-integers are schema.type. */
  integer(node: JsonObjectNode, key: string, path: string, rule: IntegerRule = {}): number | undefined {
    const value = rule.required ? this.required(node, key, path) : node.map.get(key);
    if (value === undefined) return undefined;
    return this.integerValue(value, childPointer(path, key), rule);
  }

  integerValue(value: JsonNode, path: string, rule: IntegerRule = {}): number | undefined {
    if (value.kind !== 'number' || !value.finite) {
      this.typeError(value, path, 'integer');
      return undefined;
    }
    if (!Number.isInteger(value.value)) {
      this.issues.error('schema.type', path, `Esperado inteiro, recebido ${value.raw}.`, { expected: 'integer', actual: value.value });
      return undefined;
    }
    if ((rule.min !== undefined && value.value < rule.min) || (rule.max !== undefined && value.value > rule.max)) {
      this.issues.error('schema.range', path, `O valor ${value.value} está fora de ${rule.min ?? '-∞'}…${rule.max ?? '∞'}.`, {
        expected: { min: rule.min ?? null, max: rule.max ?? null },
        actual: value.value,
      });
      return undefined;
    }
    return value.value;
  }

  /** Finite number in [min, max] (both inclusive); outside it the code is schema.range, as in C#. */
  number(node: JsonObjectNode, key: string, path: string, rule: { required?: boolean; min: number; max: number }): number | undefined {
    const value = rule.required ? this.required(node, key, path) : node.map.get(key);
    if (value === undefined) return undefined;
    const fieldPath = childPointer(path, key);
    if (value.kind !== 'number' || !value.finite) {
      this.typeError(value, fieldPath, 'number');
      return undefined;
    }
    if (value.value < rule.min || value.value > rule.max) {
      this.issues.error('schema.range', fieldPath, `O valor ${value.value} está fora de ${rule.min}…${rule.max}.`, {
        expected: { min: rule.min, max: rule.max },
        actual: value.value,
      });
      return undefined;
    }
    return value.value;
  }

  boolean(node: JsonObjectNode, key: string, path: string, required = false): boolean | undefined {
    const value = required ? this.required(node, key, path) : node.map.get(key);
    if (value === undefined) return undefined;
    if (value.kind !== 'boolean') {
      this.typeError(value, childPointer(path, key), 'boolean');
      return undefined;
    }
    return value.value;
  }

  enumeration<T extends string>(node: JsonObjectNode, key: string, path: string, values: readonly T[], required = false): T | undefined {
    const value = required ? this.required(node, key, path) : node.map.get(key);
    if (value === undefined) return undefined;
    const fieldPath = childPointer(path, key);
    if (value.kind !== 'string') {
      this.typeError(value, fieldPath, 'string');
      return undefined;
    }
    if (!(values as readonly string[]).includes(value.value)) {
      this.issues.error('schema.enum', fieldPath, `"${value.value}" não está entre ${values.join(', ')}.`, {
        expected: values,
        actual: value.value,
      });
      return undefined;
    }
    return value.value as T;
  }

  arrayLength(node: Extract<JsonNode, { kind: 'array' }>, path: string, min: number, max: number): boolean {
    if (node.items.length < min || node.items.length > max) {
      this.issues.error('schema.array_length', path, `A lista tem ${node.items.length} itens; o aceito é ${min}…${max}.`, {
        expected: { min, max },
        actual: node.items.length,
      });
      return false;
    }
    return true;
  }
}

/** number.not_finite for a literal that overflows a double. */
export function reportNotFinite(node: Extract<JsonNode, { kind: 'number' }>, path: string, issues: IssueList): void {
  issues.error('number.not_finite', path, `O número ${node.raw} não cabe num double finito.`, { actual: node.raw });
}
