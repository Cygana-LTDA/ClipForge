/**
 * DOM side of the layout lint: what is drawn after `seek(frame)` resolved.
 * Read-only on the composition: it only reads layout and computed styles
 * (getBoundingClientRect, Range.getClientRects, getComputedStyle), which the
 * seek already flushed. `setTextHidden` is the one mutation and is used only
 * by the renderer's lint profile, between two captures that never reach a
 * video.
 *
 * Coordinates are layout pixels of the 1080 × 1920 frame: the lint page runs
 * at device scale 1, and everything is taken relative to [data-cf-root].
 */

import type { ResolvedComposition } from '../composition/types.ts';
import { TEXT_MARK_ATTRIBUTES, TEXT_ROLES, type TextRole } from '../runtime/text-marks.ts';
import { groupLines, intersect, layoutScale } from './math.ts';
import type { MeasuredStroke, MeasuredText, Rect } from './types.ts';

const HIDE_ATTRIBUTE = 'data-cf-lint-hide';
const HIDE_STYLE_ID = 'cf-lint-hide-style';
const SVG_GEOMETRY = 'path, line, polyline, polygon, rect, circle, ellipse, text';
const TEXT_LIMIT = 80;
// Stand-in for an unclipped side: the result crosses CDP by value, where Infinity does not survive JSON.
const UNBOUNDED = 1e6;

export interface PageMeasurement {
  texts: MeasuredText[];
  strokes: MeasuredStroke[];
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
}

function placeOf(element: Element, composition: ResolvedComposition): Place | null {
  const sceneElement = element.closest('[data-cf-scene]');
  if (!sceneElement) return null;
  const scene = composition.scenes.findIndex((item) => item.id === sceneElement.getAttribute('data-cf-scene'));
  if (scene === -1) return null;
  const layerElement = element.closest('[data-cf-layer]');
  const resolved = composition.scenes[scene];
  if (!layerElement || resolved.kind !== 'layers') return { scene, layer: null };
  const layer = resolved.layers.findIndex((item) => item.id === layerElement.getAttribute('data-cf-layer'));
  return { scene, layer: layer === -1 ? null : layer };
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
 * not upright, by its index in `texts`: only the browser's protocol reports their real corners (render/lib/lint.mjs).
 */
export function measurePage(doc: Document, composition: ResolvedComposition, keepTilted?: (index: number, nodes: Text[]) => void): PageMeasurement {
  const win = doc.defaultView!;
  const root = doc.querySelector('[data-cf-root]');
  if (!root) return { texts: [], strokes: [] };
  // During a transition two scenes are cut, moved or dissolved into each other: where their texts pass is not where
  // they are read. The frames before and after measure both scenes, and lint/transition.ts judges what the passage hides.
  if (root.querySelector('[data-cf-transition]')) return { texts: [], strokes: [] };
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
    const key = `${place.scene}|${place.layer}|${prop}`;
    const ordinal = ordinals.get(key) ?? 0;
    ordinals.set(key, ordinal + 1);
    const fill = style.webkitTextFillColor && style.webkitTextFillColor !== style.color ? style.webkitTextFillColor : style.color;
    const content = (carrier.textContent ?? '').replace(/\s+/g, ' ').trim();
    const tilted = isTilted(parent, root, win);
    if (tilted) keepTilted?.(texts.length, nodes);
    texts.push({
      scene: place.scene,
      layer: place.layer,
      prop,
      place: carrier.getAttribute(TEXT_MARK_ATTRIBUTES.place),
      role: readRole(carrier.getAttribute(TEXT_MARK_ATTRIBUTES.role)),
      maxLines: maxLines === null ? null : Number.parseInt(maxLines, 10),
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
  return { texts, strokes: measureStrokes(root, origin, composition, win) };
}

function measureStrokes(root: Element, origin: DOMRect, composition: ResolvedComposition, win: Window): MeasuredStroke[] {
  const strokes: MeasuredStroke[] = [];
  const ordinals = new Map<string, number>();
  const add = (element: Element, kind: 'svg' | 'border', width: number, opacity: number) => {
    const place = placeOf(element, composition);
    if (!place) return;
    const tag = element.tagName.toLowerCase();
    const key = `${place.scene}|${place.layer}|${kind}|${tag}`;
    const ordinal = ordinals.get(key) ?? 0;
    ordinals.set(key, ordinal + 1);
    strokes.push({ ...place, kind, tag, ordinal, width, bounds: relative(element.getBoundingClientRect(), origin), opacity });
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
    const scale = style.getPropertyValue('vector-effect') === 'non-scaling-stroke' || !matrix ? 1 : Math.sqrt(Math.abs(matrix.a * matrix.d - matrix.b * matrix.c));
    const width = px(style.strokeWidth) * scale;
    // A gradient or pattern stroke parses as opaque; only a solid paint can be transparent.
    const alpha = style.stroke.startsWith('url(') ? 1 : paint[3];
    add(element, 'svg', width, effectiveOpacity(element, root, win) * strokeOpacity * alpha);
  }

  for (const element of Array.from(root.querySelectorAll('*'))) {
    if (element.namespaceURI === 'http://www.w3.org/2000/svg') continue;
    const style = win.getComputedStyle(element);
    if (style.visibility !== 'visible') continue;
    let widest = 0;
    let alpha = 0;
    for (const side of ['Top', 'Right', 'Bottom', 'Left'] as const) {
      const width = px(style.getPropertyValue(`border-${side.toLowerCase()}-width`));
      const kind = style.getPropertyValue(`border-${side.toLowerCase()}-style`);
      const color = parseColor(style.getPropertyValue(`border-${side.toLowerCase()}-color`));
      if (width > 0 && kind !== 'none' && kind !== 'hidden' && color[3] > 0.05) {
        widest = Math.max(widest, width);
        alpha = Math.max(alpha, color[3]);
      }
    }
    if (widest > 0) add(element, 'border', widest * drawnScale(element), effectiveOpacity(element, root, win) * alpha);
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
