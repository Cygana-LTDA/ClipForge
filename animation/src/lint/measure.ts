/**
 * DOM side of the layout lint: what is drawn after `seek(frame)` resolved.
 * Read-only on the composition: it only reads layout and computed styles
 * (getBoundingClientRect, Range.getClientRects, getComputedStyle), which the
 * seek already flushed. `setTextHidden` is the one mutation and is used only
 * by the renderer's lint profile, between two captures that never reach a
 * video.
 *
 * Coordinates are layout pixels of the frame, 1080 × 1920 or 1920 × 1080: the lint page runs
 * at device scale 1, and everything is taken relative to [data-cf-root].
 */

import { isLayered, type ResolvedComposition } from '../composition/types.ts';
import { OBJECT_MARK_ATTRIBUTES } from '../runtime/object-marks.ts';
import { TEXT_MARK_ATTRIBUTES, TEXT_ROLES, type TextRole } from '../runtime/text-marks.ts';
import { copyKey, placePath, VISIBLE_ALPHA } from './analyze.ts';
import { groupLines, intersect, isEmptyRect, layoutScale } from './math.ts';
import type { CopyPlace, MeasuredCopy, MeasuredObject, MeasuredStroke, MeasuredText, Rect, TiltedStroke } from './types.ts';

const HIDE_ATTRIBUTE = 'data-cf-lint-hide';
const HIDE_STYLE_ID = 'cf-lint-hide-style';
const SVG_GEOMETRY = 'path, line, polyline, polygon, rect, circle, ellipse, text';
const TEXT_LIMIT = 80;
/** Of motion.pattern: the index of the copy. */
const COPY_ATTRIBUTE = 'data-cf-copy';
// Stand-in for an unclipped side: the result crosses CDP by value, where Infinity does not survive JSON.
const UNBOUNDED = 1e6;

export interface PageMeasurement {
  texts: MeasuredText[];
  strokes: MeasuredStroke[];
  objects: MeasuredObject[];
  /** Absent when no pattern is on the frame. */
  copies?: MeasuredCopy[];
}

function parseColor(value: string): [number, number, number, number] {
  // Computed colors are rgb()/rgba() in Chromium; anything else (color(), keywords) is treated as opaque black,
  // which reports low contrast instead of hiding a text the lint cannot read.
  const match = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)/.exec(value);
  if (!match) return [0, 0, 0, 1];
  const alpha = match[4] === undefined ? 1 : match[4].endsWith('%') ? Number.parseFloat(match[4]) / 100 : Number.parseFloat(match[4]);
  return [Number(match[1]), Number(match[2]), Number(match[3]), alpha];
}

function px(value: string): number {
  const number = Number.parseFloat(value);
  return Number.isFinite(number) ? number : 0;
}

function relative(rect: DOMRect | DOMRectReadOnly, origin: DOMRect): Rect {
  return { left: rect.left - origin.left, top: rect.top - origin.top, right: rect.right - origin.left, bottom: rect.bottom - origin.top };
}

/** Product of the opacity of `element` and its ancestors up to (and including) `root`. */
function effectiveOpacity(element: Element, root: Element, win: Window): number {
  let opacity = 1;
  for (let node: Element | null = element; node; node = node.parentElement) {
    opacity *= px(win.getComputedStyle(node).opacity || '1');
    if (node === root) break;
  }
  return opacity;
}

/** Intersection of the overflow clips of the ancestors strictly inside `root`; the root's own clip is the frame. */
function ancestorClip(element: Element, root: Element, origin: DOMRect, win: Window): Rect | null {
  let clip: Rect | null = null;
  for (let node: Element | null = element; node && node !== root; node = node.parentElement) {
    const style = win.getComputedStyle(node);
    const clipsX = style.overflowX !== 'visible';
    const clipsY = style.overflowY !== 'visible';
    if (!clipsX && !clipsY) continue;
    const box = relative(node.getBoundingClientRect(), origin);
    // The padding box clips; borders are outside it.
    const inner: Rect = {
      left: clipsX ? box.left + px(style.borderLeftWidth) : -UNBOUNDED,
      right: clipsX ? box.right - px(style.borderRightWidth) : UNBOUNDED,
      top: clipsY ? box.top + px(style.borderTopWidth) : -UNBOUNDED,
      bottom: clipsY ? box.bottom - px(style.borderBottomWidth) : UNBOUNDED,
    };
    clip = clip ? intersect(clip, inner) : inner;
  }
  return clip;
}

/** Ratio between the drawn and the layout height of an element: the scale its ancestors' transforms apply (see layoutScale). */
function drawnScale(element: Element): number {
  return layoutScale(element.getBoundingClientRect().height, (element as HTMLElement).offsetHeight);
}

interface Place {
  scene: number;
  layer: number | null;
  copy?: CopyPlace;
}

function placeOf(element: Element, composition: ResolvedComposition): Place | null {
  const sceneElement = element.closest('[data-cf-scene]');
  if (!sceneElement) return null;
  const scene = composition.scenes.findIndex((item) => item.id === sceneElement.getAttribute('data-cf-scene'));
  if (scene === -1) return null;
  const layerElement = element.closest('[data-cf-layer]');
  const resolved = composition.scenes[scene];
  if (!layerElement || !isLayered(resolved)) return { scene, layer: null };
  const indexOf = (drawn: Element) => resolved.layers.findIndex((item) => item.id === drawn.getAttribute('data-cf-layer'));
  const layer = indexOf(layerElement);
  const copy = element.closest(`[${COPY_ATTRIBUTE}]`);
  return { scene, layer: layer === -1 ? null : layer, ...(copy && { copy: { layer: indexOf(copy.closest('[data-cf-layer]')!), index: Number(copy.getAttribute(COPY_ATTRIBUTE)) } }) };
}

const LINEAR_EPSILON = 1e-3;

/** True when a transform on the way to the root turns, slants or projects the text, so its client rects are only bounding boxes. */
function isTilted(element: Element, root: Element, win: Window): boolean {
  // Covers the transforms inside an SVG drawing, which are not CSS.
  const matrix = (element as SVGGraphicsElement).getScreenCTM?.();
  if (matrix && (Math.abs(matrix.b) > LINEAR_EPSILON || Math.abs(matrix.c) > LINEAR_EPSILON)) return true;
  for (let node: Element | null = element; node; node = node.parentElement) {
    const style = win.getComputedStyle(node);
    if (style.rotate && style.rotate !== 'none' && Number.parseFloat(style.rotate) !== 0) return true;
    const { transform } = style;
    if (transform.startsWith('matrix3d(')) return true;
    if (transform.startsWith('matrix(')) {
      const [, b, c] = transform.slice(7).split(',').map(Number);
      if (Math.abs(b) > LINEAR_EPSILON || Math.abs(c) > LINEAR_EPSILON) return true;
    }
    if (node === root) break;
  }
  return false;
}

/** Height of a line box of the element's font before any transform: what Range.getClientRects reports for an upright text. */
function fontHeight(style: CSSStyleDeclaration, doc: Document): number {
  const context = doc.createElement('canvas').getContext('2d');
  if (!context) return 0;
  context.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const metrics = context.measureText('x');
  return Math.round(metrics.fontBoundingBoxAscent) + Math.round(metrics.fontBoundingBoxDescent);
}

function textNodes(root: Element): Text[] {
  const doc = root.ownerDocument;
  const walker = doc.createTreeWalker(root, 4 /* NodeFilter.SHOW_TEXT */);
  const nodes: Text[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if ((node.nodeValue ?? '').trim().length > 0) nodes.push(node as Text);
  }
  return nodes;
}

function readRole(value: string | null): TextRole {
  return TEXT_ROLES.includes(value as TextRole) ? (value as TextRole) : 'critical';
}

/**
 * Measures every text and stroke of the frame currently drawn. `keepTilted` receives the text nodes of each text that is
 * not upright, by its index in `texts`, and `tiltedElements` the elements whose strokes are not: only the browser's
 * protocol reports their real corners (render/lib/lint.mjs).
 */
export function measurePage(doc: Document, composition: ResolvedComposition, keepTilted?: (index: number, nodes: Text[]) => void, tiltedElements: Element[] = []): PageMeasurement {
  const win = doc.defaultView!;
  const root = doc.querySelector('[data-cf-root]');
  if (!root) return { texts: [], strokes: [], objects: [] };
  // During a transition two scenes are cut, moved or dissolved into each other: where their texts pass is not where
  // they are read. The frames before and after measure both scenes, and lint/transition.ts judges what the passage hides.
  if (root.querySelector('[data-cf-transition]')) return { texts: [], strokes: [], objects: [] };
  const origin = root.getBoundingClientRect();

  // Text nodes grouped by the marked element that owns them (or by their parent when unmarked).
  const carriers = new Map<Element, Text[]>();
  for (const node of textNodes(root)) {
    const parent = node.parentElement;
    if (!parent) continue;
    const marked = parent.closest(`[${TEXT_MARK_ATTRIBUTES.prop}]`);
    const carrier = marked && root.contains(marked) ? marked : parent;
    const list = carriers.get(carrier);
    if (list) list.push(node);
    else carriers.set(carrier, [node]);
  }

  const texts: MeasuredText[] = [];
  const ordinals = new Map<string, number>();
  const range = doc.createRange();
  for (const [carrier, nodes] of carriers) {
    const place = placeOf(carrier, composition);
    if (!place) continue;
    const parent = nodes[0].parentElement!;
    const style = win.getComputedStyle(parent);
    if (style.visibility !== 'visible') continue;
    const rects: Rect[] = [];
    for (const node of nodes) {
      range.selectNodeContents(node);
      for (const rect of Array.from(range.getClientRects())) rects.push(relative(rect, origin));
    }
    const lines = groupLines(rects);
    if (lines.length === 0) continue;
    const scale = drawnScale(parent);
    const prop = carrier.getAttribute(TEXT_MARK_ATTRIBUTES.prop);
    const maxLines = carrier.getAttribute(TEXT_MARK_ATTRIBUTES.maxLines);
    const moves = carrier.getAttribute(TEXT_MARK_ATTRIBUTES.moves);
    const key = `${place.scene}|${place.layer}|${prop}${copyKey(place)}`;
    const ordinal = ordinals.get(key) ?? 0;
    ordinals.set(key, ordinal + 1);
    const fill = style.webkitTextFillColor && style.webkitTextFillColor !== style.color ? style.webkitTextFillColor : style.color;
    const content = (carrier.textContent ?? '').replace(/\s+/g, ' ').trim();
    const tilted = isTilted(parent, root, win);
    if (tilted) keepTilted?.(texts.length, nodes);
    texts.push({
      ...place,
      prop,
      place: carrier.getAttribute(TEXT_MARK_ATTRIBUTES.place),
      role: readRole(carrier.getAttribute(TEXT_MARK_ATTRIBUTES.role)),
      maxLines: maxLines === null ? null : Number.parseInt(maxLines, 10),
      ...(moves === null ? {} : { moves }),
      ordinal,
      text: [...content].slice(0, TEXT_LIMIT).join(''),
      lines,
      fontSize: px(style.fontSize) * scale,
      fontWeight: Number.parseInt(style.fontWeight, 10) || 400,
      color: parseColor(fill),
      opacity: effectiveOpacity(parent, root, win),
      clip: ancestorClip(parent, root, origin, win),
      strokeWidth: px(style.webkitTextStrokeWidth) * scale,
      ...(tilted ? { tilted: { nodes: nodes.length, fontHeight: fontHeight(style, doc), fontSize: px(style.fontSize), strokeWidth: px(style.webkitTextStrokeWidth) } } : {}),
    });
  }
  range.detach();
  const copies = measureCopies(root, origin, composition, win, new Set(carriers.keys()));
  return { texts, strokes: measureStrokes(root, origin, composition, win, tiltedElements), objects: measureObjects(root, origin, composition, win, texts), ...(copies.length > 0 && { copies }) };
}

/** Points looked at in each line of a text of a copy. */
const COPY_GRID = { across: 8, down: 3 } as const;

/** What each copy paints, and whether other copies paint over its letters. */
function measureCopies(root: Element, origin: DOMRect, composition: ResolvedComposition, win: Window, carriers: ReadonlySet<Element>): MeasuredCopy[] {
  const known = new Map<Element, boolean>();
  /** The wrappers of a copy are as big as the frame and paint nothing. */
  const paints = (element: Element) => {
    if (!known.has(element)) known.set(element, hasPaint(element, win) && effectiveOpacity(element, root, win) >= VISIBLE_ALPHA);
    return known.get(element)!;
  };
  const frame = { left: 0, top: 0, right: composition.width, bottom: composition.height };
  return Array.from(root.querySelectorAll(`[${COPY_ATTRIBUTE}]`)).flatMap((copy): MeasuredCopy[] => {
    const place = placeOf(copy, composition);
    const painted = Array.from(copy.querySelectorAll('*')).filter(paints);
    if (!place?.copy || painted.length === 0) return [];
    const boxes = painted.map((element) => relative(element.getBoundingClientRect(), origin));
    const inside = boxes.some((box) => !isEmptyRect(intersect(box, frame)));
    const covers = painted.filter((element) => carriers.has(element) && element.getAttribute(TEXT_MARK_ATTRIBUTES.role) !== 'decorative').map((carrier) => ({
      text: [...(carrier.textContent ?? '').replace(/\s+/g, ' ').trim()].slice(0, TEXT_LIMIT).join(''),
      share: coveredShare(carrier, copy, origin, frame, paints),
    }));
    const covered = covers.filter(({ share }) => share > 0).sort((a, b) => b.share - a.share)[0];
    return [{ scene: place.scene, ...place.copy, inside, ...(covered && { covered }) }];
  });
}

function coveredShare(carrier: Element, copy: Element, origin: DOMRect, frame: Rect, paints: (element: Element) => boolean): number {
  const { across, down } = COPY_GRID;
  const doc = carrier.ownerDocument;
  const range = doc.createRange();
  range.selectNodeContents(carrier);
  let [seen, covered] = [0, 0];
  for (const line of Array.from(range.getClientRects())) {
    for (let k = 0; k < across * down; k++) {
      const x = line.left + (line.width * ((k % across) + 0.5)) / across;
      const y = line.top + (line.height * (Math.floor(k / across) + 0.5)) / down;
      if (x < origin.left || y < origin.top || x - origin.left >= frame.right || y - origin.top >= frame.bottom) continue;
      seen++;
      // From the top down: the first thing painted there is what the eye sees.
      const top = doc.elementsFromPoint(x, y).find((element) => element.closest(`[${COPY_ATTRIBUTE}]`) !== null && paints(element));
      if (top && top.closest(`[${COPY_ATTRIBUTE}]`) !== copy) covered++;
    }
  }
  range.detach();
  return seen === 0 ? 0 : covered / seen;
}

/** Letters, a picture, a drawn shape, a ground or a border. */
function hasPaint(element: Element, win: Window): boolean {
  const style = win.getComputedStyle(element);
  if (style.visibility !== 'visible' || style.display === 'none') return false;
  if (element.matches(SVG_GEOMETRY)) {
    // The guard of a full frame (FullFrameSvg) is a rectangle with a fill of opacity 0.
    const shows = (paint: string, opacity: string) => paint !== 'none' && (paint.startsWith('url(') ? 1 : parseColor(paint)[3]) * px(opacity || '1') > 0.05;
    return element.closest('defs, clipPath, mask, pattern, marker, symbol') === null && (shows(style.fill, style.fillOpacity) || shows(style.stroke, style.strokeOpacity));
  }
  if (element.matches('img, canvas')) return true;
  if (Array.from(element.childNodes).some((node) => node.nodeType === 3 && (node.nodeValue ?? '').trim() !== '')) return true;
  const border = ['top', 'right', 'bottom', 'left'].some((side) => px(style.getPropertyValue(`border-${side}-width`)) > 0 && style.getPropertyValue(`border-${side}-style`) !== 'none');
  return border || style.backgroundImage !== 'none' || parseColor(style.backgroundColor)[3] > 0.05;
}

/** Points looked at in each word of a caption. */
const CAPTION_GRID = { across: 8, down: 3 } as const;

/** By marked element, the share of each caption where it is the first object behind the letters. An L-shaped cable has a big box and little in it. */
function behindCaptions(root: Element, origin: DOMRect, texts: readonly MeasuredText[]): Map<Element, Record<string, number>> {
  const points = new Map<string, number>();
  const hits = new Map<Element, Record<string, number>>();
  if (!root.querySelector(`[${OBJECT_MARK_ATTRIBUTES.name}]`)) return hits;
  const { across, down } = CAPTION_GRID;
  for (const text of texts.filter(({ role }) => role === 'caption')) {
    const path = placePath(text);
    for (const { left, top, right, bottom } of text.lines) {
      for (let k = 0; k < across * down; k++) {
        const x = left + ((right - left) * ((k % across) + 0.5)) / across;
        const y = top + ((bottom - top) * (Math.floor(k / across) + 0.5)) / down;
        points.set(path, (points.get(path) ?? 0) + 1);
        const object = root.ownerDocument.elementsFromPoint(x + origin.left, y + origin.top).map((element) => element.closest(`[${OBJECT_MARK_ATTRIBUTES.name}]`)).find((element) => element !== null);
        // A canvas is hit in its empty room too; the box of its mark says where the drawing is.
        if (!object || object.hasAttribute(OBJECT_MARK_ATTRIBUTES.box)) continue;
        const shares = hits.get(object) ?? {};
        hits.set(object, { ...shares, [path]: (shares[path] ?? 0) + 1 });
      }
    }
  }
  for (const shares of hits.values()) for (const path of Object.keys(shares)) shares[path] /= points.get(path)!;
  return hits;
}

function measureObjects(root: Element, origin: DOMRect, composition: ResolvedComposition, win: Window, texts: readonly MeasuredText[]): MeasuredObject[] {
  const behind = behindCaptions(root, origin, texts);
  return Array.from(root.querySelectorAll(`[${OBJECT_MARK_ATTRIBUTES.name}]`)).flatMap((element) => {
    const place = placeOf(element, composition);
    if (!place || win.getComputedStyle(element).visibility !== 'visible') return [];
    let bounds = relative(element.getBoundingClientRect(), origin);
    const box = element.getAttribute(OBJECT_MARK_ATTRIBUTES.box);
    if (box) {
      // In px of the element before its transforms.
      const [x, y, width, height] = box.split(' ').map(Number);
      const scale = drawnScale(element);
      const [left, top] = [bounds.left + x * scale, bounds.top + y * scale];
      bounds = { left, top, right: left + width * scale, bottom: top + height * scale };
    }
    const at = element.getAttribute(OBJECT_MARK_ATTRIBUTES.at)?.split(' ').map(Number);
    return [{ ...place, ...(at ? { at } : {}), ...(behind.has(element) ? { behind: behind.get(element)! } : {}), name: element.getAttribute(OBJECT_MARK_ATTRIBUTES.name)!, key: element.hasAttribute(OBJECT_MARK_ATTRIBUTES.key), bounds, opacity: effectiveOpacity(element, root, win) }];
  });
}

/** True when the way to the root has a 3D transform: getScreenCTM drops its perspective. */
function isProjected(element: Element, root: Element, win: Window): boolean {
  for (let node: Element | null = element; node; node = node.parentElement) {
    if (win.getComputedStyle(node).transform.startsWith('matrix3d(')) return true;
    if (node === root) break;
  }
  return false;
}

/** The stroke in pixels of the box of its outer `<svg>`, where the corners of that box place it on the frame. */
function markInSvg(graphic: SVGGraphicsElement, svg: SVGSVGElement, strokeWidth: number, fixedWidth: boolean): NonNullable<TiltedStroke['mark']> | null {
  const [own, outer, viewBox] = [graphic.getScreenCTM(), svg.getScreenCTM(), svg.getCTM()];
  if (!own || !outer || !viewBox || outer.a * outer.d === outer.b * outer.c) return null;
  // Both screen matrices drop the same perspective, so their ratio is the drawing's own transform.
  const matrix = viewBox.multiply(outer.inverse()).multiply(own);
  const box = graphic.getBBox();
  const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
  const scale = fixedWidth ? 1 : Math.sqrt(Math.abs(matrix.a * matrix.d - matrix.b * matrix.c));
  return { width: strokeWidth * scale, x: matrix.a * x + matrix.c * y + matrix.e, y: matrix.b * x + matrix.d * y + matrix.f };
}

function measureStrokes(root: Element, origin: DOMRect, composition: ResolvedComposition, win: Window, tiltedElements: Element[]): MeasuredStroke[] {
  const strokes: MeasuredStroke[] = [];
  const ordinals = new Map<string, number>();
  const elementIndex = (element: Element) => {
    const known = tiltedElements.indexOf(element);
    return known === -1 ? tiltedElements.push(element) - 1 : known;
  };
  // Hundreds of strokes share one drawing: its ancestors are read once.
  const projected = new Map<Element, boolean>();
  const add = (element: Element, kind: 'svg' | 'border', width: number, opacity: number, tilted?: () => TiltedStroke | null) => {
    const place = placeOf(element, composition);
    if (!place) return;
    const tag = element.tagName.toLowerCase();
    const key = `${place.scene}|${place.layer}|${kind}|${tag}${copyKey(place)}`;
    const ordinal = ordinals.get(key) ?? 0;
    ordinals.set(key, ordinal + 1);
    const corners = tilted?.() ?? null;
    strokes.push({ ...place, kind, tag, ordinal, width, bounds: relative(element.getBoundingClientRect(), origin), opacity, ...(corners ? { tilted: corners } : {}) });
  };

  for (const element of Array.from(root.querySelectorAll(SVG_GEOMETRY))) {
    if (element.closest('defs, clipPath, mask, pattern, marker, symbol')) continue;
    const style = win.getComputedStyle(element);
    if (style.stroke === 'none' || style.visibility !== 'visible' || style.display === 'none') continue;
    const strokeOpacity = px(style.strokeOpacity || '1');
    const paint = parseColor(style.stroke);
    const graphic = element as SVGGraphicsElement;
    const matrix = graphic.getScreenCTM?.();
    // vector-effect: non-scaling-stroke keeps the width in screen pixels.
    const fixedWidth = style.getPropertyValue('vector-effect') === 'non-scaling-stroke';
    const scale = fixedWidth || !matrix ? 1 : Math.sqrt(Math.abs(matrix.a * matrix.d - matrix.b * matrix.c));
    const width = px(style.strokeWidth) * scale;
    // A gradient or pattern stroke parses as opaque; only a solid paint can be transparent.
    const alpha = style.stroke.startsWith('url(') ? 1 : paint[3];
    let svg = graphic.ownerSVGElement;
    while (svg?.ownerSVGElement) svg = svg.ownerSVGElement;
    if (svg && !projected.has(svg)) projected.set(svg, isProjected(svg, root, win));
    add(element, 'svg', width, effectiveOpacity(element, root, win) * strokeOpacity * alpha, () => {
      if (!svg || !projected.get(svg)) return null;
      const mark = markInSvg(graphic, svg, px(style.strokeWidth), fixedWidth);
      return mark && { element: elementIndex(svg), boxWidth: svg.clientWidth, boxHeight: svg.clientHeight, mark };
    });
  }

  for (const element of Array.from(root.querySelectorAll('*'))) {
    if (element.namespaceURI === 'http://www.w3.org/2000/svg') continue;
    const style = win.getComputedStyle(element);
    if (style.visibility !== 'visible') continue;
    const widest = { horizontal: 0, vertical: 0 };
    let alpha = 0;
    for (const side of ['Top', 'Right', 'Bottom', 'Left'] as const) {
      const width = px(style.getPropertyValue(`border-${side.toLowerCase()}-width`));
      const kind = style.getPropertyValue(`border-${side.toLowerCase()}-style`);
      const color = parseColor(style.getPropertyValue(`border-${side.toLowerCase()}-color`));
      if (width > 0 && kind !== 'none' && kind !== 'hidden' && color[3] > 0.05) {
        const direction = side === 'Top' || side === 'Bottom' ? 'horizontal' : 'vertical';
        widest[direction] = Math.max(widest[direction], width);
        alpha = Math.max(alpha, color[3]);
      }
    }
    const width = Math.max(widest.horizontal, widest.vertical);
    if (width === 0) continue;
    add(element, 'border', width * drawnScale(element), effectiveOpacity(element, root, win) * alpha, () => {
      if (!isTilted(element, root, win)) return null;
      const { offsetWidth, offsetHeight } = element as HTMLElement;
      return { element: elementIndex(element), boxWidth: offsetWidth, boxHeight: offsetHeight, sides: widest };
    });
  }
  return strokes;
}

/**
 * Makes every text glyph transparent (true) or restores it (false), keeping
 * backgrounds, so a capture shows what is behind the text for the contrast
 * rule. The attribute goes on the parents of the text nodes, not on the
 * marked boxes, so a pill keeps its own background.
 */
export function setTextHidden(doc: Document, hidden: boolean): void {
  const root = doc.querySelector('[data-cf-root]');
  for (const element of Array.from(doc.querySelectorAll(`[${HIDE_ATTRIBUTE}]`))) element.removeAttribute(HIDE_ATTRIBUTE);
  doc.getElementById(HIDE_STYLE_ID)?.remove();
  if (!hidden || !root) return;
  const style = doc.createElement('style');
  style.id = HIDE_STYLE_ID;
  style.textContent =
    `[${HIDE_ATTRIBUTE}]{color:transparent!important;-webkit-text-fill-color:transparent!important;` +
    `-webkit-text-stroke-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}`;
  doc.head.appendChild(style);
  for (const node of textNodes(root)) node.parentElement?.setAttribute(HIDE_ATTRIBUTE, '');
}
