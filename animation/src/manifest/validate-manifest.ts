/**
 * Validator of `clipforge.animation-manifest` v1 and v2 (docs/index.html#animacao-manifesto).
 *
 * Runs on the generated manifest at build time (a bad declaration in code
 * fails `npm run build:manifest`) and on the fixtures. The C# validator applies
 * the same rules when the API loads the file.
 */

import { FRAME_FORMATS, type FrameFormat } from '../frame-formats.ts';
import { childPointer, fromPlain, isWellFormedUtf16, parseJson, toPlain, type JsonNode, type JsonObjectNode } from '../validate/json.ts';
import {
  ENTRY_ID_PATTERN,
  HEX_COLOR_PATTERN,
  IssueList,
  PROP_NAME_PATTERN,
  SEMVER_PATTERN,
  SHA256_PATTERN,
  SLUG_PATTERN,
  TOKEN_PATTERN,
  type ValidationIssue,
} from '../validate/issues.ts';
import { validateValue } from '../validate/props.ts';
import { INT32_MAX, Reader } from '../validate/reader.ts';
import { FIXED_PROP_KEYS, mergeProp } from './entry-formats.ts';
import {
  BASE_COLOR_TOKENS,
  BASE_FONT_TOKENS,
  MANIFEST_CONTRACT,
  MANIFEST_VERSIONS,
  PROP_TYPES,
  type AnimationManifest,
  type ItemSchema,
} from './types.ts';

export interface ManifestValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
  manifest?: AnimationManifest;
}

const COMMON_PROP_KEYS = ['type', 'required', 'default', 'label', 'description'];
const TYPE_KEYS: Record<string, string[]> = {
  text: ['maxChars', 'maxLines', 'minChars'],
  richText: ['maxChars', 'maxLines', 'minChars', 'maxKeywords'],
  number: ['min', 'max'],
  integer: ['min', 'max'],
  boolean: [],
  enum: ['values', 'brandSurface'],
  color: [],
  asset: ['kinds'],
  dataRef: [],
  layerRef: [],
  track: ['min', 'max', 'along'],
  path: [],
  pattern: [],
  list: ['of', 'min', 'max'],
  object: ['fields'],
};

export function validateManifestText(text: string): ManifestValidationResult {
  // Same as the document: a lone surrogate cannot be encoded, wherever it is.
  if (!isWellFormedUtf16(text)) {
    return { valid: false, issues: [{ severity: 'error', code: 'json.invalid', path: '', message: 'O texto contém UTF-16 inválido (surrogate isolado).' }] };
  }
  const parsed = parseJson(text);
  if (!parsed.ok) {
    return { valid: false, issues: [{ severity: 'error', code: parsed.error.code, path: parsed.error.path, message: parsed.error.message }] };
  }
  return validateManifestNode(parsed.root);
}

export function validateManifest(value: unknown): ManifestValidationResult {
  return validateManifestNode(fromPlain(value));
}

function validateManifestNode(root: JsonNode): ManifestValidationResult {
  const issues = new IssueList();
  const single = (code: string, path: string, message: string): ManifestValidationResult => ({
    valid: false,
    issues: [{ severity: 'error', code, path, message }],
  });
  if (root.kind !== 'object') return single('schema.type', '', 'A raiz do manifesto precisa ser um objeto.');
  const contract = root.map.get('contract');
  if (contract?.kind !== 'string' || contract.value !== MANIFEST_CONTRACT) {
    return single('manifest.contract_unsupported', '/contract', `O manifesto precisa ter contract "${MANIFEST_CONTRACT}".`);
  }
  const version = root.map.get('version');
  if (version?.kind !== 'number' || !MANIFEST_VERSIONS.includes(version.value)) {
    return single('manifest.version_unsupported', '/version', `Versão de manifesto não suportada; existem as versões ${MANIFEST_VERSIONS.join(' e ')}.`);
  }

  const read = new Reader(issues);
  read.closed(root, '', ['contract', 'version', 'package', 'runtime', 'brands', 'templates', 'elements']);

  const pkg = read.object(read.required(root, 'package', ''), '/package');
  if (pkg) {
    read.closed(pkg, '/package', ['name', 'version']);
    read.string(pkg, 'name', '/package', { required: true, minLength: 1, maxLength: 214 });
    read.string(pkg, 'version', '/package', { required: true, format: (v) => SEMVER_PATTERN.test(v), formatName: 'versão semântica' });
  }
  const runtime = read.object(read.required(root, 'runtime', ''), '/runtime');
  if (runtime) {
    read.closed(runtime, '/runtime', ['contractVersion']);
    // The bundle implements window.__clipforge contract 1; there is no other yet.
    read.integer(runtime, 'contractVersion', '/runtime', { required: true, min: 1, max: 1 });
  }

  validateBrands(root, read, issues);
  for (const list of ['templates', 'elements'] as const) validateEntries(root, list, version.value, read, issues);

  const valid = issues.errorCount === 0;
  return valid ? { valid, issues: issues.items, manifest: toPlain(root) as AnimationManifest } : { valid, issues: issues.items };
}

function validateBrands(root: JsonObjectNode, read: Reader, issues: IssueList): void {
  const brands = read.array(read.required(root, 'brands', ''), '/brands');
  if (!brands) return;
  read.arrayLength(brands, '/brands', 1, 64);
  const ids = new Set<string>();
  brands.items.forEach((item, i) => {
    const path = `/brands/${i}`;
    const brand = read.object(item, path);
    if (!brand) return;
    read.closed(brand, path, ['id', 'name', 'colors', 'fonts', 'surfaces']);
    const id = read.string(brand, 'id', path, { required: true, minLength: 1, maxLength: 64, format: (v) => SLUG_PATTERN.test(v), formatName: 'slug' });
    if (id !== undefined) {
      if (ids.has(id)) issues.error('schema.duplicate', `${path}/id`, `A marca "${id}" se repete.`);
      ids.add(id);
    }
    read.string(brand, 'name', path, { required: true, minLength: 1, maxLength: 80 });

    const colors = read.object(read.required(brand, 'colors', path), `${path}/colors`);
    if (colors) {
      for (const [token, value] of colors.entries) {
        const tokenPath = childPointer(`${path}/colors`, token);
        if (!TOKEN_PATTERN.test(token) || token.length > 64) {
          issues.error('manifest.brand_invalid', tokenPath, `Token de cor "${token}" mal formado.`);
        } else if (value.kind !== 'string' || !HEX_COLOR_PATTERN.test(value.value)) {
          issues.error('manifest.brand_invalid', tokenPath, `A cor "${token}" precisa ser #RRGGBB.`);
        }
      }
      const missing = BASE_COLOR_TOKENS.filter((t) => !colors.map.has(t));
      if (missing.length > 0) {
        issues.error('manifest.brand_invalid', `${path}/colors`, `Faltam tokens de cor base: ${missing.join(', ')}.`, { expected: BASE_COLOR_TOKENS });
      }
    }

    const surfaces = brand.map.get('surfaces');
    if (surfaces !== undefined) {
      const names = surfaces.kind === 'array' ? surfaces.items.map((v) => (v.kind === 'string' && v.value.length <= 64 && SLUG_PATTERN.test(v.value) ? v.value : null)) : [];
      if (names.length < 1 || names.length > 64 || names.includes(null) || new Set(names).size !== names.length) {
        issues.error('manifest.brand_invalid', `${path}/surfaces`, 'surfaces precisa ter de 1 a 64 nomes únicos (slug).');
      }
    }

    const fonts = read.array(read.required(brand, 'fonts', path), `${path}/fonts`);
    if (fonts) {
      const tokens = new Set<string>();
      fonts.items.forEach((fontItem, k) => {
        const fontPath = `${path}/fonts/${k}`;
        const font = read.object(fontItem, fontPath);
        if (!font) return;
        read.closed(font, fontPath, ['token', 'family', 'file', 'sha256', 'weight', 'style']);
        const token = read.string(font, 'token', fontPath, { required: true, minLength: 1, maxLength: 64, format: (v) => TOKEN_PATTERN.test(v), formatName: 'token' });
        // A repeated well-formed token is an error even when another field of
        // the font is invalid (same rule as repeated brand and entry ids).
        if (token !== undefined) {
          if (tokens.has(token)) issues.error('schema.duplicate', `${fontPath}/token`, `O token de fonte "${token}" se repete na marca.`);
          tokens.add(token);
        }
        read.string(font, 'family', fontPath, { required: true, minLength: 1, maxLength: 120 });
        read.string(font, 'file', fontPath, {
          required: true,
          minLength: 1,
          maxLength: 512,
          format: isRelativeFilePath,
          formatName: 'caminho relativo à raiz do repositório com /',
        });
        const sha = font.map.get('sha256');
        if (sha === undefined) issues.error('schema.required', `${fontPath}/sha256`, 'O campo obrigatório "sha256" está ausente.');
        else if (sha.kind !== 'string' || !SHA256_PATTERN.test(sha.value)) {
          issues.error('manifest.brand_invalid', `${fontPath}/sha256`, 'sha256 precisa ser hexadecimal minúsculo de 64 caracteres.');
        }
        const weight = read.object(read.required(font, 'weight', fontPath), `${fontPath}/weight`);
        if (weight) {
          read.closed(weight, `${fontPath}/weight`, ['min', 'max']);
          const min = read.integer(weight, 'min', `${fontPath}/weight`, { required: true, min: 100, max: 900 });
          // An incoherent pair is a brand problem, like the other brand rules.
          const max = read.integer(weight, 'max', `${fontPath}/weight`, { required: true, min: 100, max: 900 });
          if (min !== undefined && max !== undefined && min > max) {
            issues.error('manifest.brand_invalid', `${fontPath}/weight/max`, 'weight.min maior que weight.max.');
          }
        }
        read.enumeration(font, 'style', fontPath, ['normal', 'italic'] as const, true);
      });
      const missing = BASE_FONT_TOKENS.filter((t) => !tokens.has(t));
      if (missing.length > 0) {
        issues.error('manifest.brand_invalid', `${path}/fonts`, `Faltam fontes base: ${missing.join(', ')}.`, { expected: BASE_FONT_TOKENS });
      }
    }
  });
}

function validateEntries(root: JsonObjectNode, list: 'templates' | 'elements', manifestVersion: number, read: Reader, issues: IssueList): void {
  const entries = read.array(read.required(root, list, ''), `/${list}`);
  if (!entries) return;
  const seen = new Set<string>();
  entries.items.forEach((item, i) => {
    const path = `/${list}/${i}`;
    const entry = read.object(item, path);
    if (!entry) return;
    const errors = issues.errorCount;
    read.closed(entry, path, [...ENTRY_KEYS, ...(manifestVersion >= 2 ? ['formats'] : [])]);
    const id = read.string(entry, 'id', path, { required: true, minLength: 1, maxLength: 64, format: (v) => ENTRY_ID_PATTERN.test(v), formatName: 'id de catálogo' });
    const version = read.integer(entry, 'version', path, { required: true, min: 1, max: INT32_MAX });
    if (id !== undefined && version !== undefined) {
      const key = `${id}@${version}`;
      if (seen.has(key)) issues.error('manifest.duplicate_entry', path, `"${id}" v${version} aparece duas vezes.`);
      seen.add(key);
    }
    read.string(entry, 'name', path, { required: true, minLength: 1, maxLength: 120 });
    read.string(entry, 'description', path, { required: true, minLength: 1, maxLength: 1000 });
    read.string(entry, 'category', path, { required: true, minLength: 1, maxLength: 64, format: (v) => SLUG_PATTERN.test(v), formatName: 'slug' });
    read.string(entry, 'owner', path, { minLength: 1, maxLength: 64, format: (v) => SLUG_PATTERN.test(v), formatName: 'slug' });

    const constraints = read.object(read.required(entry, 'constraints', path), `${path}/constraints`);
    if (constraints) {
      const cPath = `${path}/constraints`;
      read.closed(constraints, cPath, ['sizes', 'alpha', 'requiresGpu', 'perspective']);
      const sizes = read.array(read.required(constraints, 'sizes', cPath), `${cPath}/sizes`);
      if (sizes) {
        read.arrayLength(sizes, `${cPath}/sizes`, 1, 16);
        sizes.items.forEach((size, k) => {
          const sizePath = `${cPath}/sizes/${k}`;
          const node = read.object(size, sizePath);
          if (!node) return;
          read.closed(node, sizePath, ['width', 'height']);
          read.integer(node, 'width', sizePath, { required: true, min: 1, max: 8192 });
          read.integer(node, 'height', sizePath, { required: true, min: 1, max: 8192 });
        });
      }
      read.boolean(constraints, 'alpha', cPath, true);
      read.boolean(constraints, 'requiresGpu', cPath, true);
      read.boolean(constraints, 'perspective', cPath);
    }

    const propsNode = read.object(read.required(entry, 'props', path), `${path}/props`);
    if (propsNode) validatePropSchemas(propsNode, `${path}/props`, read, issues);
    const rule = read.required(entry, 'durationRule', path);
    if (rule) validateDurationRule(rule, `${path}/durationRule`, propsNode, MAX_RULE_FRAMES, issues);
    // The changes are read over the base: with an error in the base, only that error is worth saying.
    if (manifestVersion >= 2 && issues.errorCount === errors) validateFormats(entry, path, propsNode!, read, issues);
  });
}

/** The vertical is the base of the entry, so it is never here. */
const CHANGED_FORMATS = FRAME_FORMATS.filter((format) => format.name !== 'vertical');

function validateFormats(entry: JsonObjectNode, path: string, props: JsonObjectNode, read: Reader, issues: IssueList): void {
  const formatsPath = `${path}/formats`;
  if (!entry.map.has('formats')) return;
  const formats = read.object(entry.map.get('formats'), formatsPath);
  if (!formats) return;
  read.closed(formats, formatsPath, CHANGED_FORMATS.map((format) => format.name));
  for (const format of CHANGED_FORMATS) {
    const at = `${formatsPath}/${format.name}`;
    if (!formats.map.has(format.name)) continue;
    const node = read.object(formats.map.get(format.name), at);
    if (!node) continue;
    read.closed(node, at, ['durationRule', 'props']);
    if (!acceptsSize(entry, format)) {
      issues.error('manifest.format_invalid', at, `A entrada não tem ${format.width} × ${format.height} em constraints.sizes, então as medidas de "${format.name}" nunca seriam usadas.`);
    }
    const rule = node.map.get('durationRule');
    if (rule) validateDurationRule(rule, `${at}/durationRule`, props, format.maxFrames, issues);
    const changes = node.map.has('props') ? read.object(node.map.get('props'), `${at}/props`) : undefined;
    if (changes) validatePropChanges(props, changes, `${at}/props`, read, issues);
  }
}

function acceptsSize(entry: JsonObjectNode, { width, height }: FrameFormat): boolean {
  const { sizes } = (toPlain(entry) as unknown as { constraints: { sizes: { width: number; height: number }[] } }).constraints;
  return sizes.some((size) => size.width === width && size.height === height);
}

/** Each change must name a prop that exists, and the prop with the change must be a schema as good as any other. */
function validatePropChanges(props: JsonObjectNode, changes: JsonObjectNode, path: string, read: Reader, issues: IssueList): void {
  for (const [name, change] of changes.entries) {
    const at = childPointer(path, name);
    const base = props.map.get(name);
    if (checkChange(base, change, at, issues)) {
      validatePropSchema(fromPlain(mergeProp(toPlain(base!) as Record<string, unknown>, toPlain(change) as Record<string, unknown>)), at, read, issues, false);
    }
  }
}

/** What the merged schema would not show: a prop that is not in the base and a key that is the same in every format. */
function checkChange(base: JsonNode | undefined, change: JsonNode, path: string, issues: IssueList): boolean {
  const errors = issues.errorCount;
  const invalid = (at: string, message: string) => issues.error('manifest.prop_schema_invalid', at, message);
  if (base?.kind !== 'object') invalid(path, 'A mudança do formato precisa apontar uma prop que a entrada já tem.');
  else if (change.kind !== 'object') invalid(path, 'A mudança do formato precisa ser um objeto.');
  else {
    for (const key of FIXED_PROP_KEYS) if (change.map.has(key)) invalid(`${path}/${key}`, `${key} é igual em todos os formatos.`);
    const [of, fields] = [change.map.get('of'), change.map.get('fields')];
    const [ownOf, ownFields] = [base.map.get('of'), base.map.get('fields')];
    if (of && ownOf) checkChange(ownOf, of, `${path}/of`, issues);
    if (fields?.kind === 'object' && ownFields?.kind === 'object') {
      for (const [name, field] of fields.entries) checkChange(ownFields.map.get(name), field, childPointer(`${path}/fields`, name), issues);
    }
  }
  return issues.errorCount === errors;
}

const ENTRY_KEYS = ['id', 'version', 'name', 'description', 'category', 'owner', 'durationRule', 'constraints', 'props'];

/** Limit of the base rule: the length of the vertical document. */
const MAX_RULE_FRAMES = 5400;

const RULE_FIELDS: Record<string, string[]> = {
  fixed: ['frames'],
  range: ['minFrames', 'maxFrames'],
  perItem: ['itemsProp', 'minFramesPerItem', 'maxFramesPerItem'],
  fromWords: [],
};

/**
 * durationRule must be present (schema.required); every problem inside it is
 * manifest.duration_rule_invalid, like prop schemas use prop_schema_invalid for
 * everything inside a prop: the rule is one declaration, read as a whole.
 */
function validateDurationRule(node: JsonNode, rulePath: string, props: JsonObjectNode | undefined, limit: number, issues: IssueList): void {
  const invalid = (at: string, message: string) => issues.error('manifest.duration_rule_invalid', at, message);
  if (node.kind !== 'object') {
    invalid(rulePath, 'durationRule precisa ser um objeto.');
    return;
  }
  const rule = node;
  const kindNode = rule.map.get('kind');
  if (kindNode?.kind !== 'string' || !Object.hasOwn(RULE_FIELDS, kindNode.value)) {
    invalid(`${rulePath}/kind`, 'durationRule.kind precisa ser fixed, range, perItem ou fromWords.');
    return;
  }
  const kind = kindNode.value;
  for (const [key] of rule.entries) {
    if (key !== 'kind' && !RULE_FIELDS[kind].includes(key)) invalid(childPointer(rulePath, key), `"${key}" não pertence a durationRule ${kind}.`);
  }
  const frames = (key: string) => {
    const value = rule.map.get(key);
    if (value === undefined || value.kind !== 'number' || !Number.isInteger(value.value) || value.value < 1 || value.value > limit) {
      invalid(`${rulePath}/${key}`, `durationRule.${key} precisa ser inteiro de 1 a ${limit}.`);
      return undefined;
    }
    return value.value;
  };
  switch (kind) {
    case 'fixed':
      frames('frames');
      return;
    case 'range': {
      const min = frames('minFrames');
      const max = frames('maxFrames');
      if (min !== undefined && max !== undefined && min > max) invalid(`${rulePath}/maxFrames`, 'minFrames maior que maxFrames.');
      return;
    }
    case 'perItem': {
      // The target is checked against the props as written, independently of
      // errors in other props; without a props object the check is skipped.
      const itemsProp = rule.map.get('itemsProp');
      if (itemsProp?.kind !== 'string') {
        invalid(`${rulePath}/itemsProp`, 'itemsProp precisa ser o nome de uma prop list de primeiro nível.');
      } else if (props) {
        const target = props.map.get(itemsProp.value);
        const targetType = target?.kind === 'object' ? target.map.get('type') : undefined;
        if (targetType?.kind !== 'string' || targetType.value !== 'list') {
          invalid(`${rulePath}/itemsProp`, 'itemsProp precisa apontar uma prop list de primeiro nível.');
        }
      }
      const min = frames('minFramesPerItem');
      const max = frames('maxFramesPerItem');
      if (min !== undefined && max !== undefined && min > max) invalid(`${rulePath}/maxFramesPerItem`, 'minFramesPerItem maior que maxFramesPerItem.');
      return;
    }
    default:
      return;
  }
}

/** Validates a props (or object.fields) map. */
function validatePropSchemas(props: JsonObjectNode, path: string, read: Reader, issues: IssueList): void {
  for (const [name, node] of props.entries) {
    const propPath = childPointer(path, name);
    if (!PROP_NAME_PATTERN.test(name)) {
      issues.error('manifest.prop_schema_invalid', propPath, `Nome de prop "${name}" inválido (^[a-z][a-zA-Z0-9]{0,47}$).`);
      continue;
    }
    validatePropSchema(node, propPath, read, issues, false);
    const along = node.kind === 'object' ? node.map.get('along') : undefined;
    if (along === undefined) continue;
    const target = along.kind === 'string' ? props.map.get(along.value) : undefined;
    const targetType = target?.kind === 'object' ? target.map.get('type') : undefined;
    if (targetType?.kind !== 'string' || targetType.value !== 'path') {
      issues.error('manifest.prop_schema_invalid', `${propPath}/along`, 'along precisa apontar uma prop path ao lado desta.');
    }
  }
}

function validatePropSchema(node: JsonNode, path: string, read: Reader, issues: IssueList, isListItem: boolean): void {
  const invalid = (at: string, message: string) => issues.error('manifest.prop_schema_invalid', at, message);
  if (node.kind !== 'object') {
    invalid(path, 'O schema da prop precisa ser um objeto.');
    return;
  }
  const typeNode = node.map.get('type');
  if (typeNode?.kind !== 'string' || !(PROP_TYPES as readonly string[]).includes(typeNode.value)) {
    invalid(`${path}/type`, `Tipo de prop desconhecido; aceitos: ${PROP_TYPES.join(', ')}.`);
    return;
  }
  const type = typeNode.value;
  // Any error in this schema skips the default checks below: a default can
  // only be judged against a coherent schema (same rule as the C# parser).
  const errors = issues.errorCount;
  const allowed = [...COMMON_PROP_KEYS, ...TYPE_KEYS[type]];
  for (const [key] of node.entries) {
    if (!allowed.includes(key)) invalid(childPointer(path, key), `"${key}" não é restrição do tipo ${type}.`);
  }
  if (isListItem) {
    // list.of describes the item value: required/default belong to the list prop.
    for (const key of ['required', 'default']) {
      if (node.map.has(key)) invalid(`${path}/${key}`, `list.of não aceita ${key}.`);
    }
  } else {
    const required = node.map.get('required');
    if (required === undefined) invalid(`${path}/required`, 'required (booleano) é obrigatório.');
    else if (required.kind !== 'boolean') invalid(`${path}/required`, 'required precisa ser booleano.');
  }
  for (const key of ['label', 'description']) {
    const value = node.map.get(key);
    if (value !== undefined && value.kind !== 'string') invalid(`${path}/${key}`, `${key} precisa ser string.`);
  }

  const int = (key: string, min: number, max: number, requiredKey: boolean): number | undefined => {
    const value = node.map.get(key);
    if (value === undefined) {
      if (requiredKey) invalid(`${path}/${key}`, `${key} é obrigatório no tipo ${type}.`);
      return undefined;
    }
    if (value.kind !== 'number' || !Number.isInteger(value.value) || value.value < min || value.value > max) {
      invalid(`${path}/${key}`, `${key} precisa ser inteiro de ${min} a ${max}.`);
      return undefined;
    }
    return value.value;
  };
  const finite = (key: string, integer: boolean): number | undefined => {
    const value = node.map.get(key);
    if (value === undefined) {
      invalid(`${path}/${key}`, `${key} é obrigatório no tipo ${type}.`);
      return undefined;
    }
    if (value.kind !== 'number' || !value.finite || (integer && !Number.isInteger(value.value))) {
      invalid(`${path}/${key}`, `${key} precisa ser número ${integer ? 'inteiro ' : ''}finito.`);
      return undefined;
    }
    return value.value;
  };

  switch (type) {
    case 'text':
    case 'richText': {
      const maxChars = int('maxChars', 1, 2000, true);
      int('maxLines', 1, 20, true);
      const minChars = int('minChars', 0, 2000, false);
      // Incoherent pairs point at the maximum, as number, list and durationRule do.
      if (maxChars !== undefined && minChars !== undefined && minChars > maxChars) {
        invalid(`${path}/maxChars`, 'maxChars menor que minChars.');
      }
      if (type === 'richText') int('maxKeywords', 0, 2000, false);
      break;
    }
    case 'number':
    case 'track':
    case 'integer': {
      const min = finite('min', type === 'integer');
      const max = finite('max', type === 'integer');
      if (min !== undefined && max !== undefined && min > max) {
        invalid(`${path}/max`, 'min maior que max.');
      }
      break;
    }
    case 'enum': {
      const values = node.map.get('values');
      if (
        values?.kind !== 'array' ||
        values.items.length < 1 ||
        values.items.length > 64 ||
        values.items.some((v) => v.kind !== 'string') ||
        new Set(values.items.map((v) => (v.kind === 'string' ? v.value : ''))).size !== values.items.length
      ) {
        invalid(`${path}/values`, 'values precisa ter de 1 a 64 strings únicas.');
      }
      const brandSurface = node.map.get('brandSurface');
      if (brandSurface !== undefined && brandSurface.kind !== 'boolean') invalid(`${path}/brandSurface`, 'brandSurface precisa ser booleano.');
      break;
    }
    case 'asset': {
      const kinds = node.map.get('kinds');
      const accepted = ['image', 'video', 'audio', 'lottie'];
      if (
        kinds?.kind !== 'array' ||
        kinds.items.length < 1 ||
        kinds.items.some((k) => k.kind !== 'string' || !accepted.includes(k.value)) ||
        new Set(kinds.items.map((k) => (k.kind === 'string' ? k.value : ''))).size !== kinds.items.length
      ) {
        invalid(`${path}/kinds`, 'kinds precisa ser subconjunto não vazio de image, video, audio, lottie.');
      }
      break;
    }
    case 'list': {
      const min = int('min', 0, 500, true);
      const max = int('max', 0, 500, true);
      if (min !== undefined && max !== undefined && min > max) {
        invalid(`${path}/max`, 'min maior que max.');
      }
      const of = node.map.get('of');
      if (of === undefined) invalid(`${path}/of`, 'of é obrigatório no tipo list.');
      else validatePropSchema(of, `${path}/of`, read, issues, true);
      break;
    }
    case 'object': {
      const fields = node.map.get('fields');
      if (fields?.kind !== 'object' || fields.entries.length < 1 || fields.entries.length > 64) {
        invalid(`${path}/fields`, 'fields precisa ter de 1 a 64 props.');
      }
      if (fields?.kind === 'object') validatePropSchemas(fields, `${path}/fields`, read, issues);
      break;
    }
    default:
      break;
  }

  const defaultNode = node.map.get('default');
  if (defaultNode === undefined || isListItem || issues.errorCount !== errors) return;
  const defaultPath = `${path}/default`;
  const required = node.map.get('required');
  if (required?.kind === 'boolean' && required.value) {
    issues.error('manifest.default_invalid', defaultPath, 'Prop obrigatória não pode ter default.');
    return;
  }
  // The default must pass the prop's own validation, with no document context:
  // colors only as hex or base token, no asset or series can be referenced, and a track is a fixed value.
  const scratch = new IssueList();
  validateValue(
    defaultNode,
    toPlain(node) as ItemSchema,
    defaultPath,
    { documentVersion: null, brandColors: null, brandSurfaces: null, assets: null, dataIds: null, siblingLayerIds: null, colorMode: 'manifest-default' },
    scratch,
  );
  if (defaultNode.kind === 'null' || scratch.errorCount > 0) {
    issues.error('manifest.default_invalid', defaultPath, 'O default não passa na validação da própria prop.', {
      actual: toPlain(defaultNode),
      hint: scratch.items[0]?.message,
    });
  }
}

/**
 * Font file path relative to the repository root: forward slashes only, no
 * leading slash, no drive or other colon, no control character and no empty,
 * "." or ".." segment (same rule as AnimationFormats.IsRelativeFilePath).
 */
function isRelativeFilePath(value: string): boolean {
  if (value.length === 0 || value.startsWith('/') || value.includes('\\') || value.includes(':')) return false;
  for (let i = 0; i < value.length; i++) {
    const c = value.charCodeAt(i);
    if (c <= 0x1f || (c >= 0x7f && c <= 0x9f)) return false;
  }
  return value.split('/').every((segment) => segment.length > 0 && segment !== '.' && segment !== '..');
}
