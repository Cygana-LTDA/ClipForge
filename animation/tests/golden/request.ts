// What `node tests/golden/run.ts` was asked for. Every argument has to be understood: an ignored one ran all the suites,
// or none of the wanted ones, and the end still said «ok».

export interface GoldenRequest {
  /** Undefined: all of them. */
  suites?: string[];
  update: boolean;
  out?: string;
  frames?: number[];
  doc?: string;
  jobs: number;
}

const WITH_VALUE = ['--suite', '--out', '--frames', '--doc', '--jobs'];

/** The names that contain the word, or share its first part. */
function alike(word: string, names: readonly string[]): string[] {
  const first = word.split('-')[0];
  const inside = word === '' ? [] : names.filter((name) => name.includes(word));
  return (inside.length > 0 || first === '' ? inside : names.filter((name) => name.startsWith(first) || first.startsWith(name))).slice(0, 5);
}

export function parseGoldenRequest(args: readonly string[], known: readonly string[]): GoldenRequest {
  const values = new Map<string, string[]>();
  let update = false;
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === '--update') {
      update = true;
    } else if (WITH_VALUE.includes(arg)) {
      const value = args[++i];
      if (value === undefined || value === '' || value.startsWith('--')) throw new Error(`${arg} está sem valor`);
      values.set(arg, [...(values.get(arg) ?? []), value]);
    } else {
      throw new Error(`argumento desconhecido: ${arg}${arg.startsWith('-') ? '' : ' (o conjunto vai em --suite)'}`);
    }
  }
  const one = (name: string): string | undefined => {
    const given = values.get(name) ?? [];
    if (given.length > 1) throw new Error(`${name} foi dado ${given.length} vezes`);
    return given[0];
  };

  const asked = values.get('--suite')?.flatMap((list) => list.split(',')).map((name) => name.trim());
  const suites = asked && [...new Set(asked)];
  for (const name of suites ?? []) {
    if (known.includes(name)) continue;
    const close = alike(name, known);
    throw new Error(`suite desconhecida: «${name}»${close.length > 0 ? `. Parecidas: ${close.join(', ')}` : ` (${known.join(', ')})`}`);
  }
  const [out, doc, list] = [one('--out'), one('--doc'), one('--frames')];
  if (!suites && (update || out !== undefined || list !== undefined || doc !== undefined)) throw new Error('--update, --out, --frames e --doc exigem --suite');
  if (suites && suites.length > 1 && (list !== undefined || doc !== undefined)) throw new Error('--frames e --doc valem para uma suite só');
  if (update && (list !== undefined || doc !== undefined)) throw new Error('--update grava só os quadros dourados padrão do demo');
  const frames = list?.split(',').map((frame) => (/^\d+$/.test(frame.trim()) ? Number(frame) : NaN));
  if (frames?.some(Number.isNaN)) throw new Error(`--frames pede números inteiros separados por vírgula: ${list}`);
  const jobs = Number(one('--jobs') ?? 1);
  if (!Number.isInteger(jobs) || jobs < 1 || jobs > 8) throw new Error('--jobs pede um inteiro de 1 a 8');
  return { suites, update, out, frames, doc, jobs };
}
