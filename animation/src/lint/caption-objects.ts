/**
 * What the caption is over (docs/index.html#animacao-lint): a marked object that matters or a text, for as long as it is
 * there, and any marked object that moves on its own under it. Only warnings: whether it hurts is for the eye to say.
 * Pure and streaming, like analyze.ts.
 */
import { intersect, isEmptyRect, union, FRAME_RECT } from './math.ts';
import { copyKey, placePath, textPath, VISIBLE_ALPHA } from './analyze.ts';
import { LintCodes, type FrameMeasurement, type LintIssue, type Rect } from './types.ts';

/** Overlap with what matters or with a text, as a share of the smaller of the two boxes: one line across a face is little of the face. */
export const COVERED_SHARE = 0.2;
/** For what only passes: share of the caption that has it right behind the letters. */
export const PASSING_SHARE = 0.1;
/** px per frame from which something moves: in the world of its scene when the mark says where it is, on the frame when not. */
export const MOVING_SPEED = 4;
/** Samples farther apart than this do not tell a movement (the API measures every 10th frame). */
const MAX_GAP = 12;
const NAMED = 3;

interface Caption {
  path: string;
  box: Rect;
}

interface Thing {
  name: string;
  key: boolean;
  box: Rect;
  /** One place for each element of it. */
  at: number[][];
  behind: Record<string, number>;
}

interface Found {
  frame: number;
  share: number;
  name: string;
  moves: boolean;
}

const area = (box: Rect) => (isEmptyRect(box) ? 0 : (box.right - box.left) * (box.bottom - box.top));
const middle = (box: Rect) => ({ x: (box.left + box.right) / 2, y: (box.top + box.bottom) / 2 });

/** How far it went by itself between two samples, px. */
function travelled(from: Thing, to: Thing): number {
  if (from.at.length > 0 && from.at.length === to.at.length) return Math.max(...to.at.map((place, i) => Math.hypot(...place.map((value, axis) => value - from.at[i][axis]))));
  // A part came or left: the ones on both sides cannot be told apart, and an object of the world has no other clue.
  if (from.at.length > 0 || to.at.length > 0) return 0;
  const [a, b] = [middle(from.box), middle(to.box)];
  return Math.hypot(b.x - a.x, b.y - a.y);
}

export class CaptionObjectsLint {
  /** By caption, then by what it is over: the worst sample. */
  private readonly found = new Map<string, Map<string, Found>>();
  private before: { frame: number; things: Map<string, Thing> } | null = null;
  private readonly frame: Rect;

  constructor(frame: Rect = FRAME_RECT) {
    this.frame = frame;
  }

  add({ frame, texts, objects = [] }: FrameMeasurement): void {
    const boxes = new Map<string, Rect[]>();
    const others: { name: string; box: Rect }[] = [];
    for (const text of texts) {
      const drawn = union(text.lines);
      if (!drawn || text.color[3] * text.opacity < VISIBLE_ALPHA) continue;
      const box = intersect(text.clip ? intersect(drawn, text.clip) : drawn, this.frame);
      if (isEmptyRect(box)) continue;
      if (text.role === 'caption') boxes.set(placePath(text), [...(boxes.get(placePath(text)) ?? []), box]);
      else if (text.role !== 'decorative') others.push({ name: `o texto "${text.text}" (${textPath(text)})`, box });
    }
    const captions: Caption[] = [...boxes].map(([path, list]) => ({ path, box: union(list)! }));

    const things = new Map<string, Thing>();
    for (const object of objects) {
      const box = intersect(object.bounds, this.frame);
      if (object.opacity < VISIBLE_ALPHA || isEmptyRect(box)) continue;
      const id = `${object.scene}|${object.layer}|${object.name}${copyKey(object)}`;
      const known = things.get(id);
      const behind = { ...known?.behind };
      // A caption that is still invisible covers nothing.
      for (const [path, share] of Object.entries(object.behind ?? {})) if (boxes.has(path)) behind[path] = (behind[path] ?? 0) + share;
      things.set(id, { name: object.name, key: object.key || (known?.key ?? false), box: known ? union([known.box, box])! : box, at: [...(known?.at ?? []), ...(object.at ? [object.at] : [])], behind });
    }

    for (const caption of captions) {
      for (const { name, box } of [...others, ...[...things.values()].filter(({ key }) => key)]) {
        const share = area(intersect(caption.box, box)) / Math.min(area(caption.box), area(box));
        if (share >= COVERED_SHARE) this.keep(caption.path, { frame, share, name, moves: false });
      }
    }

    const { before } = this;
    if (before && frame > before.frame && frame - before.frame <= MAX_GAP) {
      for (const [id, thing] of things) {
        const last = before.things.get(id);
        if (!last || thing.key) continue;
        if (travelled(last, thing) / (frame - before.frame) < MOVING_SPEED) continue;
        for (const [at, { behind }] of [[before.frame, last], [frame, thing]] as const) {
          for (const [path, share] of Object.entries(behind)) if (share >= PASSING_SHARE) this.keep(path, { frame: at, share, name: thing.name, moves: true });
        }
      }
    }
    this.before = { frame, things };
  }

  private keep(path: string, found: Found): void {
    const list = this.found.get(path) ?? new Map<string, Found>();
    this.found.set(path, list);
    const known = list.get(found.name);
    if (!known || found.share > known.share) list.set(found.name, found);
  }

  /** One per caption, at the frame where it covers the most of what matters most: something still before something that passes. */
  issues(): LintIssue[] {
    return [...this.found].map(([path, list]) => {
      const found = [...list.values()].sort((a, b) => Number(a.moves) - Number(b.moves) || b.share - a.share || a.frame - b.frame);
      const [worst, ...rest] = found;
      const say = ({ name, moves, frame }: Found) => (moves ? `${name} passa por baixo (quadro ${frame})` : `${name} fica coberto (quadro ${frame})`);
      return {
        severity: 'warning' as const,
        code: LintCodes.captionObjectOverlap,
        path,
        frame: worst.frame,
        message: worst.moves ? `Um objeto que se move passa por baixo da legenda: ${worst.name}.` : `A legenda cobre ${worst.name}.`,
        expected: 'legenda sem nada que importe por baixo',
        actual: [...found.slice(0, NAMED).map(say), ...(found.length > NAMED ? [`e mais ${rest.length + 1 - NAMED}`] : [])].join('; '),
        hint: `Aviso: olhe o quadro ${worst.frame}. Se atrapalhar, mude ${path} ou o lugar do que está por baixo.`,
      };
    });
  }
}
