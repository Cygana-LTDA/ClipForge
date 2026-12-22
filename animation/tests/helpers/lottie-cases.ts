// Cases of the Lottie validator shared with C# (fixtures/lottie/cases.json).
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fixturesRoot } from './fixtures.ts';

export interface LottieCase {
  name: string;
  set?: Record<string, unknown>;
  remove?: string[];
  issues: [string, string][];
}

export interface LottieCases {
  layerTypes: number[];
  maskModes: string[];
  shapes: Record<string, string[]>;
  base: unknown;
  cases: LottieCase[];
  texts: { name: string; text: string; issues: [string, string][] }[];
}

export function lottieCases(): LottieCases {
  return JSON.parse(readFileSync(join(fixturesRoot, 'lottie', 'cases.json'), 'utf8')) as LottieCases;
}

/** A copy of `base` with the `set` pointers written and then the `remove` pointers deleted, in order. */
export function applyLottieCase(base: unknown, item: Pick<LottieCase, 'set' | 'remove'>): unknown {
  const copy = JSON.parse(JSON.stringify(base)) as unknown;
  const locate = (pointer: string): [Record<string, unknown>, string] => {
    const tokens = pointer.slice(1).split('/');
    const last = tokens.pop() as string;
    return [tokens.reduce((node, token) => (node as Record<string, unknown>)[token], copy) as Record<string, unknown>, last];
  };
  for (const [pointer, value] of Object.entries(item.set ?? {})) {
    const [parent, key] = locate(pointer);
    parent[key] = value;
  }
  for (const pointer of item.remove ?? []) {
    const [parent, key] = locate(pointer);
    if (Array.isArray(parent)) parent.splice(Number(key), 1);
    else delete parent[key];
  }
  return copy;
}
