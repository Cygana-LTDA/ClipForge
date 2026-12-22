/**
 * Validator of a project asset of kind `lottie` (docs/index.html#animacao-assets): what the pinned lottie-web
 * (SVG player without expressions, `lottie_light`) draws the same way at any frame, in any seek order. Everything
 * the player would ignore, replace or fetch in silence is an error with the pointer of the offending node.
 *
 * Twin of `AnimationLottie` in ClipForge.Core, which refuses the file at import; the renderer runs this one on the
 * bytes it is about to draw. The shared cases are in fixtures/lottie/cases.json: same (code, path) set in both.
 *
 * It checks the structure it walks, not every property value: a file that passes and still breaks the player is
 * reported by the runtime (`runtime.asset_load_failed` / `runtime.render_failed`), never drawn half way.
 */

import { IssueList, type ValidationIssue } from './issues.ts';
import { childPointer, decodeUtf8, parseJson, type JsonNode, type JsonObjectNode } from './json.ts';

/** Same limit as a document (AnimationStrictJson.MaxBytes): an animation above it is usually embedded bitmaps. */
export const MAX_LOTTIE_BYTES = 2 * 1024 * 1024;
export const MAX_LOTTIE_SIDE = 8192;
export const MAX_LOTTIE_FRAME_RATE = 120;
export const MAX_LOTTIE_SECONDS = 600;
/** Layers after every precomp is expanded: nested precomps multiply, so a small file could freeze the page. */
export const MAX_LOTTIE_LAYERS = 2000;
/** Blend modes 0 to 15 are CSS mix-blend-mode; the player drops the others (add, hard mix) in silence. */
export const MAX_LOTTIE_BLEND_MODE = 15;

/** Layer types the SVG player draws: precomp, solid, image, null, shape, text. */
export const LOTTIE_LAYER_TYPES = [0, 1, 2, 3, 4, 5] as const;
/** Mask modes: none, add, subtract, intersect (lighten, darken and difference are drawn as add). */
export const LOTTIE_MASK_MODES = ['n', 'a', 's', 'i'] as const;
/** Shape items the light player registers, with the properties it reads without checking. */
export const LOTTIE_SHAPES: Readonly<Record<string, readonly string[]>> = {
  gr: [],
  sh: ['ks'],
  rc: ['s', 'p', 'r'],
  el: ['s', 'p'],
  sr: ['p', 'pt', 'r', 'or', 'os'],
  fl: ['c', 'o'],
  st: ['c', 'o', 'w'],
  gf: ['g', 's', 'e', 'o'],
  gs: ['g', 's', 'e', 'o', 'w'],
  no: [],
  tr: [],
  tm: ['s', 'e', 'o'],
  rd: ['r'],
  pb: ['a'],
  zz: ['s', 'r', 'pt'],
  op: ['a', 'ml'],
  rp: ['c', 'o', 'tr'],
};
/** Transform properties that only exist in 3D. */
export const LOTTIE_3D_TRANSFORM = ['rx', 'ry', 'rz', 'or'] as const;

/** Raster image inside the file. SVG is out: it could carry scripts, fonts and links of its own. */
const EMBEDDED_IMAGE = /^data:image\/(?:png|jpeg|jpg|webp);base64,[A-Za-z0-9+/]+={0,2}$/;
const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;
const VERSION = /^([0-9]{1,4})\.([0-9]{1,4})(?:\.([0-9]{1,4}))?$/;

export interface LottieInfo {
  width: number;
  height: number;
  frameRate: number;
  /** Whole frames of the composition at `frameRate`, as the player counts them. */
  frames: number;
}

export interface LottieValidationResult {
  issues: ValidationIssue[];
  /** Only when there is no error. */
  info: LottieInfo | null;
}

/** Validates the bytes of a Lottie file. */
export function validateLottie(bytes: Uint8Array): LottieValidationResult {
  const issues = new IssueList();
  const stop = (code: string, path: string, message: string) => {
    issues.error(code, path, message);
    return { issues: issues.items, info: null };
  };
  const hasBom = bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf;
  const size = bytes.length - (hasBom ? 3 : 0);
  if (size > MAX_LOTTIE_BYTES) return stop('json.invalid', '', `O arquivo tem ${size} bytes; o máximo é ${MAX_LOTTIE_BYTES} (2 MiB).`);
  const text = decodeUtf8(bytes);
  if (text === null) return stop('json.invalid', '', 'O arquivo não é UTF-8 válido.');
  const parsed = parseJson(text);
  if (!parsed.ok) return stop(parsed.error.code, parsed.error.path, parsed.error.message);
  if (parsed.root.kind !== 'object') return stop('lottie.structure_invalid', '', 'A raiz de um Lottie é um objeto JSON.');
  const info = new LottieWalk(issues).run(parsed.root);
  return { issues: issues.items, info: issues.errorCount === 0 ? info : null };
}

interface Comp {
  layers: JsonNode[];
  path: string;
}

class LottieWalk {
  private readonly issues: IssueList;
  /** Asset id -> its layers (precomp) or null (image). The first of a repeated id wins, as in the player. */
  private readonly assets = new Map<string, Comp | null>();
  /** Font name -> `family\0style`, and the glyphs embedded as shapes (`family\0style\0character`). */
  private readonly fonts = new Map<string, string>();
  private readonly glyphs = new Set<string>();

  constructor(issues: IssueList) {
    this.issues = issues;
  }

  run(root: JsonObjectNode): LottieInfo | null {
    for (const [key, value] of root.entries) if (key !== 'meta') this.anywhere(value, key, childPointer('', key));
    const info = this.header(root);
    this.flat(root, '');
    if (root.map.has('slots')) this.unsupported('/slots', 'Slots (temas) não são aceitos: exporte com os valores finais.');
    this.readFonts(root);
    const comps = this.readAssets(root);
    const main = this.array(root, 'layers', '');
    if (main === null) return null;
    if (main.length === 0) this.structure('/layers', 'layers está vazio: não há nada para desenhar.');
    const all = [{ layers: main, path: '/layers' }, ...comps];
    for (const comp of all) this.layers(comp);
    this.expansion(all[0], comps);
    return info;
  }

  // ---- Helpers ----------------------------------------------------------------------------------------------------

  private structure(path: string, message: string): void {
    this.issues.error('lottie.structure_invalid', path, message);
  }

  private unsupported(path: string, message: string): void {
    this.issues.error('lottie.feature_unsupported', path, message);
  }

  private object(node: JsonNode | undefined, path: string, what: string): JsonObjectNode | null {
    if (node?.kind === 'object') return node;
    this.structure(path, `${what} precisa ser um objeto.`);
    return null;
  }

  private array(parent: JsonObjectNode, key: string, path: string): JsonNode[] | null {
    const node = parent.map.get(key);
    if (node?.kind === 'array') return node.items;
    this.structure(childPointer(path, key), `${key} precisa ser uma lista.`);
    return null;
  }

  private number(parent: JsonObjectNode, key: string, path: string): number | null {
    const node = parent.map.get(key);
    if (node?.kind === 'number' && node.finite) return node.value;
    // A number that overflows a double was already reported by `anywhere`.
    if (node?.kind !== 'number') this.structure(childPointer(path, key), `${key} precisa ser um número.`);
    return null;
  }

  private string(parent: JsonObjectNode, key: string, path: string): string | null {
    const node = parent.map.get(key);
    if (node?.kind === 'string') return node.value;
    this.structure(childPointer(path, key), `${key} precisa ser um texto.`);
    return null;
  }

  // ---- Whole tree -------------------------------------------------------------------------------------------------

  /**
   * After Effects expressions are a string under `x` next to the property they drive. The light player does not run
   * them (it would draw the baked value), so they are refused wherever they are; `x` that is an object, a number or
   * a list is ordinary data (separated positions, easing handles).
   */
  private anywhere(node: JsonNode, key: string | null, path: string): void {
    if (node.kind === 'string') {
      if (key === 'x') this.issues.error('lottie.expression', path, 'Expressões não são aceitas: converta em quadros-chave antes de exportar.');
    } else if (node.kind === 'number') {
      if (!node.finite) this.structure(path, 'Número fora do alcance de um double.');
    } else if (node.kind === 'object') {
      for (const [name, value] of node.entries) this.anywhere(value, name, childPointer(path, name));
    } else if (node.kind === 'array') {
      node.items.forEach((item, index) => this.anywhere(item, null, childPointer(path, index)));
    }
  }

  private header(root: JsonObjectNode): LottieInfo | null {
    const version = this.string(root, 'v', '');
    if (version !== null) {
      const match = VERSION.exec(version);
      if (!match || Number(match[1]) * 10000 + Number(match[2]) < 40008) {
        this.issues.error('lottie.version_unsupported', '/v', 'Versão do formato anterior à 4.8 (ou ilegível): exporte de novo com o Bodymovin 5 ou mais novo.');
      }
    }
    const inside = (key: string, min: number, max: number): number | null => {
      const value = this.number(root, key, '');
      if (value === null || (value >= min && value <= max)) return value;
      this.issues.error('lottie.range_invalid', `/${key}`, `${key} precisa ficar entre ${min} e ${max}.`);
      return null;
    };
    const width = inside('w', 1, MAX_LOTTIE_SIDE);
    const height = inside('h', 1, MAX_LOTTIE_SIDE);
    const frameRate = inside('fr', 1, MAX_LOTTIE_FRAME_RATE);
    const start = inside('ip', 0, MAX_LOTTIE_FRAME_RATE * MAX_LOTTIE_SECONDS);
    const end = this.number(root, 'op', '');
    if (width === null || height === null || frameRate === null || start === null || end === null) return null;
    const frames = Math.floor(end - start);
    if (frames < 1 || frames > frameRate * MAX_LOTTIE_SECONDS) {
      this.issues.error('lottie.range_invalid', '/op', `A animação precisa durar de 1 quadro a ${MAX_LOTTIE_SECONDS} s (op − ip).`);
      return null;
    }
    return { width, height, frameRate, frames };
  }

  /** A switch that must be absent or 0. */
  private off(node: JsonObjectNode, key: string, path: string, message: string): void {
    const value = node.map.get(key);
    if (value !== undefined && !(value.kind === 'number' && value.value === 0)) this.unsupported(childPointer(path, key), message);
  }

  /** 3D switch of the composition or of a layer. */
  private flat(node: JsonObjectNode, path: string): void {
    this.off(node, 'ddd', path, '3D não é desenhado pelo player SVG.');
  }

  private transform(node: JsonNode | undefined, path: string): void {
    const transform = this.object(node, path, 'A transformação');
    if (transform === null) return;
    for (const key of LOTTIE_3D_TRANSFORM) if (transform.map.has(key)) this.unsupported(childPointer(path, key), 'Rotação 3D não é desenhada pelo player SVG.');
  }

  private blend(node: JsonObjectNode, path: string): void {
    const mode = node.map.get('bm');
    if (mode === undefined) return;
    if (mode.kind !== 'number' || !Number.isInteger(mode.value) || mode.value < 0 || mode.value > MAX_LOTTIE_BLEND_MODE) {
      this.unsupported(childPointer(path, 'bm'), `Modo de mesclagem fora de 0 a ${MAX_LOTTIE_BLEND_MODE}: o player o ignora.`);
    }
  }

  // ---- Fonts and assets -------------------------------------------------------------------------------------------

  /**
   * Text is accepted only as glyph shapes (`chars`): without them the player loads `fPath` from the network or falls
   * back to a system font.
   */
  private readFonts(root: JsonObjectNode): void {
    const chars = root.map.get('chars');
    if (chars !== undefined && chars.kind !== 'array') this.structure('/chars', 'chars precisa ser uma lista.');
    if (chars?.kind === 'array') {
      chars.items.forEach((item, index) => {
        const path = childPointer('/chars', index);
        const char = this.object(item, path, 'O glifo');
        if (char === null) return;
        const character = this.string(char, 'ch', path);
        const style = this.string(char, 'style', path);
        const family = this.string(char, 'fFamily', path);
        this.number(char, 'size', path);
        this.number(char, 'w', path);
        this.off(char, 't', path, 'Glifo em precomposição não é aceito: só em formas.');
        const data = this.object(char.map.get('data'), childPointer(path, 'data'), 'data');
        const shapes = data?.map.get('shapes');
        if (shapes !== undefined) {
          const at = `${path}/data/shapes`;
          if (shapes.kind !== 'array' || shapes.items.length === 0) this.structure(at, 'shapes do glifo precisa ser uma lista com um grupo (ou ficar ausente no espaço).');
          else {
            if (!isShape(shapes.items[0], 'gr')) this.structure(childPointer(at, 0), 'O primeiro item do glifo precisa ser um grupo (gr).');
            this.shapes(shapes.items, at);
          }
        }
        if (character !== null && style !== null && family !== null) this.glyphs.add(`${family}\0${style}\0${character}`);
      });
    }
    const fonts = root.map.get('fonts');
    if (fonts === undefined) return;
    const table = this.object(fonts, '/fonts', 'fonts');
    const list = table && this.array(table, 'list', '/fonts');
    (list ?? []).forEach((item, index) => {
      const path = childPointer('/fonts/list', index);
      const font = this.object(item, path, 'A fonte');
      if (font === null) return;
      const name = this.string(font, 'fName', path);
      const family = this.string(font, 'fFamily', path);
      const style = this.string(font, 'fStyle', path);
      if (chars === undefined) this.missingFont(path, 'A fonte não está embutida');
      if (name !== null && family !== null && style !== null && !this.fonts.has(name)) this.fonts.set(name, `${family}\0${style}`);
    });
  }

  private missingFont(path: string, reason: string): void {
    this.issues.error('lottie.font_not_embedded', path, `${reason}: exporte com "Glyphs" ligado ou converta o texto em formas.`);
  }

  private readAssets(root: JsonObjectNode): Comp[] {
    const comps: Comp[] = [];
    if (!root.map.has('assets')) return comps;
    (this.array(root, 'assets', '') ?? []).forEach((item, index) => {
      const path = childPointer('/assets', index);
      const asset = this.object(item, path, 'O asset');
      if (asset === null) return;
      const id = this.string(asset, 'id', path);
      if (id !== null && this.assets.has(id)) this.reference(childPointer(path, 'id'), 'O id repete o de outro asset.');
      const known = id === null || this.assets.has(id);
      if (asset.map.has('layers')) {
        const layers = this.array(asset, 'layers', path);
        const comp = { layers: layers ?? [], path: `${path}/layers` };
        if (!known) this.assets.set(id, comp);
        if (layers !== null) comps.push(comp);
        return;
      }
      if (!known) this.assets.set(id, null);
      if (asset.map.has('t')) {
        this.unsupported(childPointer(path, 't'), 'Dados externos e sequências de imagens não são aceitos.');
        return;
      }
      this.number(asset, 'w', path);
      this.number(asset, 'h', path);
      const file = asset.map.get('p');
      const embedded = asset.map.get('e');
      if (file?.kind !== 'string' || !EMBEDDED_IMAGE.test(file.value) || embedded?.kind !== 'number' || embedded.value !== 1) {
        this.issues.error('lottie.image_external', childPointer(path, 'p'), 'A imagem precisa estar dentro do arquivo (e: 1 e p com data:image/png, jpeg ou webp em base64).');
      }
    });
    return comps;
  }

  private reference(path: string, message: string): void {
    this.issues.error('lottie.reference_invalid', path, message);
  }

  // ---- Layers -----------------------------------------------------------------------------------------------------

  private layers(comp: Comp): void {
    const indexes = new Map<number, number>();
    comp.layers.forEach((layer, index) => {
      const ind = layer.kind === 'object' ? layer.map.get('ind') : undefined;
      if (ind?.kind === 'number' && !indexes.has(ind.value)) indexes.set(ind.value, index);
    });
    comp.layers.forEach((node, index) => {
      const path = childPointer(comp.path, index);
      const layer = this.object(node, path, 'A camada');
      if (layer === null) return;
      this.flat(layer, path);
      this.blend(layer, path);
      for (const key of ['ip', 'op', 'st']) this.number(layer, key, path);
      const type = this.number(layer, 'ty', path);
      if (type === null) return;
      if (!(LOTTIE_LAYER_TYPES as readonly number[]).includes(type)) {
        this.unsupported(childPointer(path, 'ty'), `Tipo de camada ${type} não é aceito: use precomposição, sólido, imagem, nulo, forma ou texto.`);
        return;
      }
      this.transform(layer.map.get('ks'), childPointer(path, 'ks'));
      this.effects(layer, path);
      this.masks(layer, path);
      this.links(comp, layer, index, path, indexes);
      if (type === 0) {
        this.number(layer, 'w', path);
        this.number(layer, 'h', path);
        this.asset(layer, path, true);
      } else if (type === 1) {
        this.number(layer, 'sw', path);
        this.number(layer, 'sh', path);
        const color = this.string(layer, 'sc', path);
        if (color !== null && !HEX_COLOR.test(color)) this.structure(childPointer(path, 'sc'), 'sc precisa ser #RRGGBB.');
      } else if (type === 2) {
        this.asset(layer, path, false);
      } else if (type === 4) {
        const shapes = this.array(layer, 'shapes', path);
        if (shapes !== null) this.shapes(shapes, childPointer(path, 'shapes'));
      } else if (type === 5) {
        this.text(layer, path);
      }
    });
  }

  private effects(layer: JsonObjectNode, path: string): void {
    for (const [key, what] of [['ef', 'Efeito'], ['sy', 'Estilo de camada']] as const) {
      const list = layer.map.get(key);
      if (list === undefined) continue;
      if (list.kind !== 'array') this.structure(childPointer(path, key), `${key} precisa ser uma lista.`);
      else list.items.forEach((_, index) => this.unsupported(`${path}/${key}/${index}`, `${what} não é desenhado pelo player: converta em formas ou remova.`));
    }
  }

  private masks(layer: JsonObjectNode, path: string): void {
    if (!layer.map.has('masksProperties')) return;
    (this.array(layer, 'masksProperties', path) ?? []).forEach((item, index) => {
      const at = `${path}/masksProperties/${index}`;
      const mask = this.object(item, at, 'A máscara');
      if (mask === null) return;
      const mode = this.string(mask, 'mode', at);
      if (mode !== null && !(LOTTIE_MASK_MODES as readonly string[]).includes(mode)) this.unsupported(`${at}/mode`, `Modo de máscara "${mode}" não é aceito: use somar, subtrair ou interseção.`);
      this.object(mask.map.get('pt'), `${at}/pt`, 'O caminho da máscara');
      this.object(mask.map.get('o'), `${at}/o`, 'A opacidade da máscara');
    });
  }

  /** Parent and track matte: a missing target is dropped by the player in silence; a parent cycle never ends. */
  private links(comp: Comp, layer: JsonObjectNode, index: number, path: string, indexes: ReadonlyMap<number, number>): void {
    if (layer.map.has('parent')) {
      const parent = this.number(layer, 'parent', path);
      if (parent !== null) {
        const at = childPointer(path, 'parent');
        let position = indexes.get(parent);
        if (position === undefined) this.reference(at, `Nenhuma camada da composição tem ind ${parent}.`);
        for (let step = 0; position !== undefined && step < comp.layers.length; step++) {
          if (position === index) {
            this.reference(at, 'A camada é ascendente de si mesma.');
            break;
          }
          const node = comp.layers[position];
          const next = node.kind === 'object' ? node.map.get('parent') : undefined;
          position = next?.kind === 'number' ? indexes.get(next.value) : undefined;
        }
      }
    }
    if (!layer.map.has('tt')) return;
    const mode = this.number(layer, 'tt', path);
    if (mode === null || mode === 0) return;
    if (!Number.isInteger(mode) || mode < 0 || mode > 4) this.unsupported(childPointer(path, 'tt'), 'Tipo de matte desconhecido: 1 a 4.');
    if (layer.map.has('tp')) {
      const target = this.number(layer, 'tp', path);
      if (target !== null && indexes.get(target) === undefined) this.reference(childPointer(path, 'tp'), `Nenhuma camada da composição tem ind ${target}.`);
    } else if (index === 0) this.reference(childPointer(path, 'tt'), 'A camada usa a de cima como matte e é a primeira.');
  }

  private asset(layer: JsonObjectNode, path: string, comp: boolean): void {
    const id = this.string(layer, 'refId', path);
    if (id === null) return;
    const asset = this.assets.get(id);
    if (asset === undefined || (asset !== null) !== comp) this.reference(childPointer(path, 'refId'), `"${id}" não é ${comp ? 'uma precomposição' : 'uma imagem'} de assets.`);
  }

  private text(layer: JsonObjectNode, path: string): void {
    const at = childPointer(path, 't');
    const text = this.object(layer.map.get('t'), at, 'O texto');
    if (text === null) return;
    this.object(text.map.get('p'), `${at}/p`, 'p');
    this.object(text.map.get('m'), `${at}/m`, 'm');
    (this.array(text, 'a', at) ?? []).forEach((item, index) => {
      const animator = this.object(item, `${at}/a/${index}`, 'O animador');
      if (animator === null) return;
      this.object(animator.map.get('a'), `${at}/a/${index}/a`, 'a');
      const selector = this.object(animator.map.get('s'), `${at}/a/${index}/s`, 'O seletor');
      // The player shuffles the letters with Math.random.
      if (selector !== null) this.off(selector, 'rn', `${at}/a/${index}/s`, 'Ordem aleatória do texto muda a cada render.');
    });
    const source = this.object(text.map.get('d'), `${at}/d`, 'd');
    const keys = source && this.array(source, 'k', `${at}/d`);
    if (keys === null) return;
    if (keys.length === 0) this.structure(`${at}/d/k`, 'O texto precisa de ao menos um quadro-chave.');
    keys.forEach((item, index) => {
      const key = `${at}/d/k/${index}`;
      const frame = this.object(item, key, 'O quadro-chave do texto');
      const value = frame && this.object(frame.map.get('s'), `${key}/s`, 's');
      if (value === null) return;
      const name = this.string(value, 'f', `${key}/s`);
      const content = this.string(value, 't', `${key}/s`);
      if (name === null || content === null) return;
      const font = this.fonts.get(name);
      if (font === undefined) {
        this.missingFont(`${key}/s/f`, `A fonte "${name}" não está em fonts.list`);
        return;
      }
      // Line breaks (CR, LF, ETX) have no glyph.
      const absent = [...content].find((c) => c !== '\r' && c !== '\n' && c !== '\u0003' && !this.glyphs.has(`${font}\0${c}`));
      if (absent !== undefined) this.missingFont(`${key}/s/t`, `Falta em chars o glifo de "${absent}"`);
    });
  }

  private shapes(items: readonly JsonNode[], path: string): void {
    items.forEach((item, index) => {
      const at = childPointer(path, index);
      const shape = this.object(item, at, 'O item de forma');
      const type = shape && this.string(shape, 'ty', at);
      if (shape === null || type === null) return;
      const required = Object.hasOwn(LOTTIE_SHAPES, type) ? LOTTIE_SHAPES[type] : undefined;
      if (required === undefined) {
        this.unsupported(`${at}/ty`, `Item de forma "${type}" não é aceito${type === 'mm' ? ' (mesclar caminhos): aplique a operação antes de exportar' : ''}.`);
        return;
      }
      this.blend(shape, at);
      for (const key of required) this.object(shape.map.get(key), childPointer(at, key), key);
      if (type === 'gr') {
        const children = this.array(shape, 'it', at);
        if (children !== null) this.shapes(children, `${at}/it`);
      } else if (type === 'tr') this.transform(shape, at);
      else if (type === 'rp' && shape.map.get('tr')?.kind === 'object') this.transform(shape.map.get('tr'), `${at}/tr`);
      else if (type === 'sr') {
        // Only a star (sy 1) has the inner radius and roundness.
        const star = this.number(shape, 'sy', at);
        if (star === 1) for (const key of ['ir', 'is']) this.object(shape.map.get(key), `${at}/${key}`, key);
      }
    });
  }

  /** Precomp cycles (each closing reference is reported) and the number of layers once everything is expanded. */
  private expansion(main: Comp, comps: readonly Comp[]): void {
    const totals = new Map<Comp, number>();
    const open = new Set<Comp>();
    let cyclic = false;
    const visit = (comp: Comp): number => {
      const known = totals.get(comp);
      if (known !== undefined) return known;
      open.add(comp);
      let total = 0;
      comp.layers.forEach((layer, index) => {
        total += 1;
        if (layer.kind !== 'object') return;
        const type = layer.map.get('ty');
        const id = layer.map.get('refId');
        const target = type?.kind === 'number' && type.value === 0 && id?.kind === 'string' ? this.assets.get(id.value) : null;
        if (!target) return;
        if (open.has(target)) {
          cyclic = true;
          this.reference(`${comp.path}/${index}/refId`, 'A precomposição contém a si mesma.');
        } else total += visit(target);
      });
      open.delete(comp);
      totals.set(comp, total);
      return total;
    };
    for (const comp of comps) visit(comp);
    const total = visit(main);
    if (!cyclic && total > MAX_LOTTIE_LAYERS) {
      this.issues.error('lottie.limit_exceeded', '/layers', `Com as precomposições expandidas são mais de ${MAX_LOTTIE_LAYERS} camadas.`);
    }
  }
}

function isShape(node: JsonNode, type: string): boolean {
  const ty = node.kind === 'object' ? node.map.get('ty') : undefined;
  return ty?.kind === 'string' && ty.value === type;
}
