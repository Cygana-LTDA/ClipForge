/**
 * Validation of prop values against the manifest's prop language, defaults
 * resolution and word counting for the reading-speed warning.
 *
 * Shared by the document validator (template props, layer props, nested
 * objects and list items) and by the manifest validator (each `default` must
 * pass the validation of its own prop).
 */

import { retiredValue } from '../catalog/retired.ts';
import type { ItemSchema, PropSchema } from '../manifest/types.ts';
import { BASE_COLOR_TOKENS } from '../manifest/types.ts';
import { nodeShare, resolvePath } from '../time/path.ts';
import { resolvePattern } from '../time/pattern.ts';
import { resolveTrack, trackRangeIssues, type Track, type TrackTiming } from '../time/track.ts';
import { childPointer, toPlain, type JsonNode } from './json.ts';
import type { LayerRefUse } from './layer-hosting.ts';
import { reportNotFinite } from './reader.ts';
import {
  HEX_COLOR_PATTERN,
  TOKEN_PATTERN,
  codePointLength,
  hasForbiddenControl,
  type IssueList,
} from './issues.ts';

export interface PropContext {
  /** Entry the props are of, for the message about a value that was withdrawn (catalog/retired.ts). */
  entryId?: string;
  /** Version of the document, or null for a manifest default. Assets of kind `lottie` came with v2. */
  documentVersion: number | null;
  /** Color tokens of the document's brand; null when the brand is unknown (token check suppressed). */
  brandColors: ReadonlySet<string> | null;
  /** Surfaces of the document's brand; null when the brand is unknown or its manifest does not list them (not checked). */
  brandSurfaces: readonly string[] | null;
  /** Project assets by lowercase id -> kind; null means "no asset can be referenced" (manifest defaults). */
  assets: ReadonlyMap<string, string> | null;
  /**
   * Series ids of data[]. null in a document means data itself is malformed,
   * which suppresses the dataRef lookup (the data error explains it). Manifest
   * defaults never reference a series, whatever this holds (see colorMode).
   */
  dataIds: ReadonlySet<string> | null;
  /**
   * Lowercase ids of the other layers of the scene; empty in a template scene. null when a layer of the scene has no
   * readable id, which suppresses the layerRef lookup (that layer's own error explains it). Manifest defaults never
   * name a layer.
   */
  siblingLayerIds: ReadonlySet<string> | null;
  /**
   * 'manifest-default' validates a manifest default: colors only as hex or a
   * base token (so they work with every brand), and no asset, series or layer can be
   * referenced because they belong to a project or document.
   */
  colorMode: 'document' | 'manifest-default';
  /** Collector of the layers named by the props of one layer (for the hosting circles). */
  layerRefs?: LayerRefUse[];
  /** Collector of the track props: they are checked once the duration of the layer or scene is known (checkTrack). */
  tracks?: TrackUse[];
  /** Collector of referenced series ids (for data.unused). */
  usedDataIds?: Set<string>;
}

/** One `track` prop as written. */
export interface TrackUse {
  path: string;
  value: unknown;
  min: number;
  max: number;
  /** Of the path it walks (TrackTiming.nodeAt). */
  nodeAt?: TrackTiming['nodeAt'];
}

/** `/scenes/0/layers/2/props/x` is `x`: what a component asks useTracks for. */
export const propOf = ({ path }: Pick<TrackUse, 'path'>) => path.slice(path.lastIndexOf('/') + 1);

/** Reports the errors of a track prop and returns it with its points on frames, or null (an error, or timing not known). */
export function checkTrack(use: TrackUse, timing: TrackTiming, issues: IssueList): Track | null {
  const { track, issues: found } = resolveTrack(use.value, { ...timing, nodeAt: use.nodeAt, prop: propOf(use) });
  if (track) found.push(...trackRangeIssues(track, use.min, use.max));
  for (const { code, path, message } of found) issues.error(code, use.path + path, message);
  return found.length > 0 ? null : track;
}

export type RichTextParse = { ok: true; visible: string; keywords: number } | { ok: false; reason: string };

/**
 * Parses `[[keyword]]` markup: no nesting, no empty keyword, no line break inside
 * a keyword, no stray `[[` or `]]`. Single brackets are ordinary characters.
 */
export function parseRichText(value: string): RichTextParse {
  let visible = '';
  let keywords = 0;
  let inside = false;
  let keywordLength = 0;
  let i = 0;
  while (i < value.length) {
    if (value.startsWith('[[', i)) {
      if (inside) return { ok: false, reason: 'palavra-chave aninhada' };
      inside = true;
      keywordLength = 0;
      i += 2;
      continue;
    }
    if (value.startsWith(']]', i)) {
      if (!inside) return { ok: false, reason: ']] sem [[ correspondente' };
      if (keywordLength === 0) return { ok: false, reason: 'palavra-chave vazia' };
      inside = false;
      keywords++;
      i += 2;
      continue;
    }
    const ch = value[i];
    if (inside) {
      if (ch === '\n') return { ok: false, reason: 'quebra de linha dentro de palavra-chave' };
      keywordLength++;
    }
    visible += ch;
    i++;
  }
  if (inside) return { ok: false, reason: '[[ sem ]] correspondente' };
  return { ok: true, visible, keywords };
}

function jsonTypeName(node: JsonNode): string {
  return node.kind;
}

function checkControlChars(value: string, path: string, issues: IssueList): void {
  if (hasForbiddenControl(value)) {
    issues.error('props.text.invalid_char', path, 'O texto tem caractere de controle; só \\n é permitido.');
  }
}

function checkTextLimits(
  visible: string,
  schema: { maxChars: number; maxLines: number; minChars?: number },
  path: string,
  issues: IssueList,
): void {
  const length = codePointLength(visible);
  const minChars = schema.minChars ?? 1;
  if (length > schema.maxChars) {
    issues.error('props.text.too_long', path, `O texto tem ${length} caracteres; o máximo é ${schema.maxChars}.`, {
      expected: { maxChars: schema.maxChars },
      actual: length,
    });
  } else if (length < minChars) {
    issues.error('props.text.too_short', path, `O texto tem ${length} caracteres; o mínimo é ${minChars}.`, {
      expected: { minChars },
      actual: length,
    });
  }
  const lines = visible.split('\n').length;
  if (lines > schema.maxLines) {
    issues.error('props.text.too_many_lines', path, `O texto tem ${lines} linhas; o máximo é ${schema.maxLines}.`, {
      expected: { maxLines: schema.maxLines },
      actual: lines,
    });
  }
}

/**
 * Validates one value. A literal that overflows a double is number.not_finite
 * only where the prop is a number or integer; elsewhere it is a plain props.type
 * (same rule as the C# validator).
 */
export function validateValue(node: JsonNode, schema: ItemSchema, path: string, ctx: PropContext, issues: IssueList): void {
  const typeError = (expected: string) =>
    issues.error('props.type', path, `Tipo inválido: esperado ${expected}, recebido ${jsonTypeName(node)}.`, {
      expected,
      actual: jsonTypeName(node),
    });

  switch (schema.type) {
    case 'text': {
      if (node.kind !== 'string') return typeError('string');
      checkControlChars(node.value, path, issues);
      checkTextLimits(node.value, schema, path, issues);
      return;
    }
    case 'richText': {
      if (node.kind !== 'string') return typeError('string');
      // A control character is wrong with or without markup, so it is checked on
      // the raw value first. Invalid markup suppresses only the checks that need
      // the visible text: length, lines and keyword count.
      checkControlChars(node.value, path, issues);
      const parsed = parseRichText(node.value);
      if (!parsed.ok) {
        issues.error('props.rich_text.markup', path, `Marcação [[ ]] inválida: ${parsed.reason}.`, {
          hint: 'Use [[palavra]] sem aninhar, sem palavra vazia e sem quebra de linha dentro.',
        });
        return;
      }
      checkTextLimits(parsed.visible, schema, path, issues);
      if (schema.maxKeywords !== undefined && parsed.keywords > schema.maxKeywords) {
        issues.error(
          'props.rich_text.too_many_keywords',
          path,
          `O texto tem ${parsed.keywords} palavras-chave; o máximo é ${schema.maxKeywords}.`,
          { expected: { maxKeywords: schema.maxKeywords }, actual: parsed.keywords },
        );
      }
      return;
    }
    case 'number': {
      if (node.kind !== 'number') return typeError('number');
      if (!node.finite) return reportNotFinite(node, path, issues);
      if (node.value < schema.min || node.value > schema.max) {
        issues.error('props.number.out_of_range', path, `O valor ${node.value} está fora de ${schema.min}…${schema.max}.`, {
          expected: { min: schema.min, max: schema.max },
          actual: node.value,
        });
      }
      return;
    }
    case 'integer': {
      if (node.kind !== 'number') return typeError('integer');
      if (!node.finite) return reportNotFinite(node, path, issues);
      // Integers are accepted by value (90.0 is 90): JSON.parse cannot tell them apart.
      if (!Number.isInteger(node.value)) {
        issues.error('props.integer.not_integer', path, `O valor ${node.value} tem parte fracionária.`, {
          actual: node.value,
        });
        return;
      }
      if (node.value < schema.min || node.value > schema.max) {
        issues.error('props.number.out_of_range', path, `O valor ${node.value} está fora de ${schema.min}…${schema.max}.`, {
          expected: { min: schema.min, max: schema.max },
          actual: node.value,
        });
      }
      return;
    }
    case 'boolean': {
      if (node.kind !== 'boolean') return typeError('boolean');
      return;
    }
    case 'enum': {
      if (node.kind !== 'string') return typeError('string');
      if (!schema.values.includes(node.value)) {
        issues.error('props.enum.invalid', path, retiredValue(ctx.entryId ?? '', node.value) ?? `"${node.value}" não está entre os valores aceitos.`, {
          expected: schema.values,
          actual: node.value,
        });
      } else if (schema.brandSurface && ctx.brandSurfaces && !ctx.brandSurfaces.includes(node.value)) {
        // `values` lists the surfaces of every kit: without this, the one of another brand only fails in the render.
        issues.error('props.enum.invalid', path, `A marca do documento não tem a superfície "${node.value}".`, {
          expected: ctx.brandSurfaces,
          actual: node.value,
        });
      }
      return;
    }
    case 'color': {
      if (node.kind !== 'string') return typeError('string');
      validateColor(node.value, path, ctx, issues);
      return;
    }
    case 'asset': {
      if (node.kind !== 'string') return typeError('string');
      const kind = ctx.assets?.get(node.value.toLowerCase());
      if (kind === undefined) {
        issues.error('props.asset.not_found', path, `O asset ${node.value} não existe no projeto.`, { actual: node.value });
      } else if (!(schema.kinds as string[]).includes(kind)) {
        issues.error('props.asset.kind_not_allowed', path, `O asset é do tipo ${kind}; aceitos: ${schema.kinds.join(', ')}.`, {
          expected: schema.kinds,
          actual: kind,
        });
      } else if (kind === 'lottie' && ctx.documentVersion === 1) {
        issues.error('props.asset.kind_not_allowed', path, 'Um asset do tipo lottie exige o documento na versão 2.', {
          actual: kind,
          hint: 'Mude version para 2: os demais campos continuam iguais.',
        });
      }
      return;
    }
    case 'dataRef': {
      if (node.kind !== 'string') return typeError('string');
      if (ctx.colorMode === 'manifest-default' || (ctx.dataIds !== null && !ctx.dataIds.has(node.value))) {
        issues.error('props.data_ref.not_found', path, `A série "${node.value}" não existe em data[].`, {
          actual: node.value,
        });
      } else {
        ctx.usedDataIds?.add(node.value);
      }
      return;
    }
    case 'layerRef': {
      if (node.kind !== 'string') return typeError('string');
      if (ctx.colorMode === 'manifest-default' || (ctx.siblingLayerIds !== null && !ctx.siblingLayerIds.has(node.value.toLowerCase()))) {
        issues.error('props.layer_ref.not_found', path, `"${node.value}" não é o id de outra camada desta cena.`, {
          actual: node.value,
          hint: 'Aponte o id (UUID) de outra camada da mesma cena. Uma camada não hospeda a si mesma.',
        });
      } else {
        ctx.layerRefs?.push({ path, target: node.value.toLowerCase() });
      }
      return;
    }
    case 'track': {
      if (node.kind !== 'object') return typeError('object');
      const use: TrackUse = { path, value: toPlain(node), min: schema.min, max: schema.max };
      if (ctx.colorMode === 'manifest-default') {
        // Points depend on the duration of a layer that does not exist yet.
        if (['points', 'repeat', 'wobble'].some((key) => node.map.has(key))) issues.error('props.type', path, 'O default de um valor animado é fixo: { "value": 0 }.');
        else checkTrack(use, { durationFrames: null }, issues);
      } else {
        ctx.tracks?.push(use);
      }
      return;
    }
    case 'path': {
      if (node.kind !== 'object') return typeError('object');
      for (const issue of resolvePath(toPlain(node)).issues) issues.error(issue.code, path + issue.path, issue.message);
      return;
    }
    case 'pattern': {
      if (node.kind !== 'object') return typeError('object');
      for (const issue of resolvePattern(toPlain(node)).issues) issues.error(issue.code, path + issue.path, issue.message);
      return;
    }
    case 'list': {
      if (node.kind !== 'array') return typeError('array');
      if (node.items.length < schema.min || node.items.length > schema.max) {
        issues.error('props.list.length', path, `A lista tem ${node.items.length} itens; o aceito é ${schema.min}…${schema.max}.`, {
          expected: { min: schema.min, max: schema.max },
          actual: node.items.length,
        });
      }
      node.items.forEach((item, index) => validateValue(item, schema.of, childPointer(path, index), ctx, issues));
      return;
    }
    case 'object': {
      if (node.kind !== 'object') return typeError('object');
      validateProps(node, schema.fields, path, ctx, issues);
      return;
    }
  }
}

function validateColor(value: string, path: string, ctx: PropContext, issues: IssueList): void {
  if (HEX_COLOR_PATTERN.test(value)) return;
  if (!TOKEN_PATTERN.test(value) || value.length > 64) {
    issues.error('props.color.invalid', path, `"${value}" não é #RRGGBB nem token de cor.`, {
      expected: '#RRGGBB ou token da marca',
      actual: value,
    });
    return;
  }
  if (ctx.colorMode === 'manifest-default') {
    if (!(BASE_COLOR_TOKENS as readonly string[]).includes(value)) {
      issues.error('props.color.unknown_token', path, `Default de cor só pode ser hex ou token base (bg, fg, accent, muted).`, {
        expected: BASE_COLOR_TOKENS,
        actual: value,
      });
    }
    return;
  }
  // Unknown brand suppresses the token check (the brand error already explains it).
  if (ctx.brandColors && !ctx.brandColors.has(value)) {
    issues.error('props.color.unknown_token', path, `O token "${value}" não existe nas cores da marca.`, {
      expected: [...ctx.brandColors],
      actual: value,
    });
  }
}

/** Validates a closed props object (template props, layer props or an `object` value). */
export function validateProps(
  node: JsonNode,
  schemas: Record<string, PropSchema>,
  path: string,
  ctx: PropContext,
  issues: IssueList,
): void {
  if (node.kind !== 'object') {
    issues.error('schema.type', path, 'props precisa ser um objeto.', { expected: 'object', actual: node.kind });
    return;
  }
  for (const [key] of node.entries) {
    if (!Object.hasOwn(schemas, key)) {
      issues.error('props.unknown', childPointer(path, key), `A prop "${key}" não existe no manifesto.`, {
        expected: Object.keys(schemas),
      });
    }
  }
  for (const [name, schema] of Object.entries(schemas)) {
    const value = node.map.get(name);
    const propPath = childPointer(path, name);
    if (value === undefined) {
      if (schema.required) issues.error('props.required', propPath, `A prop obrigatória "${name}" está ausente.`);
      continue;
    }
    // null is never "absent": an optional prop with null is a type error.
    if (value.kind === 'null') {
      issues.error('props.type', propPath, `null não é aceito em "${name}"; omita a prop para usar o default.`, {
        expected: schema.type,
        actual: 'null',
      });
      continue;
    }
    validateValue(value, schema, propPath, ctx, issues);
    const use = ctx.tracks?.at(-1);
    if (schema.type === 'track' && schema.along && use?.path === propPath) use.nodeAt = nodesOf(node.map.get(schema.along));
  }
}

/** The nodes a value may name. null when the path has an error, which was reported on it. */
function nodesOf(written: JsonNode | undefined): TrackTiming['nodeAt'] {
  const { path } = resolvePath(written && toPlain(written));
  return path && ((id) => nodeShare(path, id));
}

function sortKeys(value: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const key of Object.keys(value).sort()) out[key] = value[key];
  return out;
}

function cloneJson<T>(value: T): T {
  return value === undefined ? value : (JSON.parse(JSON.stringify(value)) as T);
}

function resolveValue(value: unknown, schema: ItemSchema): unknown {
  if (schema.type === 'object' && value !== null && typeof value === 'object' && !Array.isArray(value)) {
    return resolveProps(value as Record<string, unknown>, schema.fields);
  }
  if (schema.type === 'list' && Array.isArray(value)) {
    return value.map((item) => resolveValue(item, schema.of));
  }
  return value;
}

/**
 * Props of the resolved composition: present values plus defaults for absent
 * optional props, recursively inside objects and list items. Keys are sorted so
 * the C# and TypeScript compositions serialize the same way. The stored
 * document is never changed; defaults only exist in the composition.
 */
export function resolveProps(props: Record<string, unknown>, schemas: Record<string, PropSchema>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [name, schema] of Object.entries(schemas)) {
    if (Object.hasOwn(props, name)) out[name] = resolveValue(props[name], schema);
    else if (schema.default !== undefined) out[name] = resolveValue(cloneJson(schema.default), schema);
  }
  return sortKeys(out);
}

/** Words are runs of non-white-space separated by Unicode white space (C#: `AnimationPropValidator.CountWords`). */
export function countWords(text: string): number {
  return text.split(/\s+/u).filter((word) => word.length > 0).length;
}

/**
 * Visible text of every text and richText value (defaults included), recursively, in schema order. A richText
 * value contributes its visible text (markers removed); one that does not parse contributes its raw string.
 */
export function visibleTexts(props: Record<string, unknown>, schemas: Record<string, PropSchema>): string[] {
  const texts: string[] = [];
  const visit = (value: unknown, schema: ItemSchema): void => {
    if (schema.type === 'text' && typeof value === 'string') texts.push(value);
    else if (schema.type === 'richText' && typeof value === 'string') {
      const parsed = parseRichText(value);
      texts.push(parsed.ok ? parsed.visible : value);
    } else if (schema.type === 'list' && Array.isArray(value)) value.forEach((item) => visit(item, schema.of));
    else if (schema.type === 'object' && value !== null && typeof value === 'object') {
      for (const [name, field] of Object.entries(schema.fields)) {
        visit((value as Record<string, unknown>)[name], field);
      }
    }
  };
  for (const [name, schema] of Object.entries(schemas)) visit(props[name], schema);
  return texts;
}

/**
 * Words the viewer reads for the first time, for `text.reading_speed` (user decision of 17/12/2026). A text
 * value identical (same string) to one already on screen in the previous scene does not count, and a value
 * repeated inside the same props counts once. That keeps a persistent stage from warning: the node labels of
 * `flow.handoff` travel unchanged from scene to scene, and the country codes of a map repeat across keyframes, focus and scenes; none of that is new reading. Whole values are compared,
 * not words, so a title that changes one word counts in full. Only the warning changes: validity, the
 * composition and the pixels do not. MIRRORS `AnimationPropValidator.CountNewWords` (C#); the shared fixture
 * `reading-speed-persistent-text` keeps both in step.
 */
export function countNewWords(texts: readonly string[], alreadyOnScreen: ReadonlySet<string>): number {
  const seen = new Set(alreadyOnScreen);
  let total = 0;
  for (const text of texts) {
    if (seen.has(text)) continue;
    seen.add(text);
    total += countWords(text);
  }
  return total;
}
