/**
 * Pure model of flow.handoff (no React): a DISPLAY LIST of the frame, built
 * from the props, the phase, the scene-relative frame and the narration words.
 * Handoff.tsx only paints it. Any frame is computed directly, in any seek
 * order, and the continuity rule (the last frame of phase N equals the first
 * frame of phase N+1 with the same story props) is testable by comparing two
 * display lists (tests/flow-handoff.test.ts).
 *
 * Determinism (references/new-template.md, "Armadilhas"): nothing here reads a
 * clock, a random source or the DOM; dimming is an OPAQUE color mix toward the
 * background (never opacity or rgba on text); zoom is computed geometry (a
 * camera applied to every point and size), never a CSS/SVG transform of the
 * stage. Opacity is used only on SVG strokes, as the diagram elements do.
 */

import { MOTION_V1 } from '../../../brand/motion-v1.ts';
import { pencilShapes } from '../../../elements/diagram/pen-cursor/geometry.ts';
import { arrowWings, dashPolyline, ellipsePoints, jitter, pointOnPolyline, polylineLength, quadraticPoints, roundedRectPoints, truncatePolyline, type Pt } from '../../../elements/diagram/path.ts';
import type { TextMark } from '../../../runtime/text-marks.ts';
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { spring } from '../../../time/spring.ts';
import { iconAt, REGISTER_SCREEN } from './icons.ts';
import type { HandoffPhase, HandoffProps, HandoffSlot } from './manifest.ts';

// ---------------------------------------------------------------- geometry & time

const FPS = 30;
/** Motion of v1, frozen: the brand of the document no longer changes it (brand/motion-v1.ts). */
const ENTER = cubicBezier(...MOTION_V1.enterCurve);
const SPRING = MOTION_V1.spring;

/** 0..1 eased progress of `frame` over [start, start + frames]. */
export function ease(frame: number, start: number, frames: number): number {
  if (frames <= 0) return frame >= start ? 1 : 0;
  return interpolate(frame, [start, start + frames], [0, 1], { easing: ENTER });
}

/** Linear 0..1 ramp. */
export function ramp(frame: number, start: number, frames: number): number {
  if (frames <= 0) return frame >= start ? 1 : 0;
  return interpolate(frame, [start, start + frames], [0, 1]);
}

/** Spring "pop" from `from` to 1 starting at `start`; `from` before it. */
export function pop(frame: number, start: number, from: number): number {
  if (frame < start) return from;
  return spring({ frame: frame - start, fps: FPS, from, to: 1, config: SPRING });
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lerpPt = (a: Pt, b: Pt, t: number): Pt => ({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t) });
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** `#RRGGBB` mixed toward `to` by t (0 = a), as an opaque color. */
export function mixHex(a: string, b: string, t: number): string {
  const k = clamp(t, 0, 1);
  const ch = (hex: string, i: number) => Number.parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16);
  const out = [0, 1, 2].map((i) => Math.round(ch(a, i) + (ch(b, i) - ch(a, i)) * k).toString(16).padStart(2, '0'));
  return `#${out.join('')}`.toUpperCase();
}

// ---------------------------------------------------------------- layout (world = 1080 x 1920 at zoom 1)

// The stage fills the usable band of the frame (overline at y 262 down to the queue at ~1240, above the caption at
// ~1310): read on a phone, nodes and labels need this size (F6 review of the first Lotus piece, 15/12/2026).
export const PATIENT = { x: 490, y: 1000 } as const;
export const PATIENT_CARD = 200;
export const PARTY_CARD = 156;
/** Gap between a docked ticket's center and the top edge of the node card (the chip overlaps the edge a little). */
const TICKET_DOCK_GAP = 8;
const PATIENT_ICON = 130;
const PARTY_ICON = 94;
const CARD_RADIUS = 24;
const LABEL_SIZE = 38;
const LABEL_GAP = 14;
const ICON_STROKE = 6;
const LINK_WIDTH = 4;
/** Where the ticket waits "without an owner" (between the parties and the patient). */
export const LIMBO = { x: 490, y: 790 } as const;
/** Party slots: 3 parties = left, top, right; 2 = left, right. */
export const PARTY_SLOTS: Record<number, readonly Pt[]> = {
  2: [{ x: 205, y: 700 }, { x: 775, y: 700 }],
  3: [{ x: 205, y: 700 }, { x: 490, y: 480 }, { x: 775, y: 700 }],
};
/** Team slots of `merge` (2–4 members), around the patient. */
export const MEMBER_SLOTS: Record<number, readonly Pt[]> = {
  2: [{ x: 235, y: 720 }, { x: 745, y: 720 }],
  3: [{ x: 235, y: 740 }, { x: 490, y: 500 }, { x: 745, y: 740 }],
  4: [{ x: 245, y: 700 }, { x: 735, y: 700 }, { x: 735, y: 1060 }, { x: 245, y: 1060 }],
};
/** Screen anchor of the fault close-up. */
const FAULT_ANCHOR = { x: 480, y: 760 } as const;
/** Readout row (screen-anchored): new value left, old value right. */
export const READOUT = { y: 1158, newX: 275, oldX: 712 } as const;
const MONO_SIZE = 34;
const CLOCK = { right: 870, y: 382, size: 38 } as const;
const OVERLINE = { x: 490, y: 262, size: 34 } as const;
const TAG = { x: 490, y: 1405, size: 28 } as const;
const QUEUE = { dy: 215, glyph: 48, spacing: 54, maxZoom: 1.1, maxY: 1222 } as const;
/** Widest the close lockup may be: the conservative box is 810 px wide; 70 px of air for the browser's font metrics. */
const LOCKUP_MAX_WIDTH = 740;
/** Frames the first auto hop of a scene is already under way at frame 0 (the hook shows motion on frame 0). */
export const PREROLL = 6;

export function partySlot(count: number, index: number): Pt {
  const slots = PARTY_SLOTS[count] ?? PARTY_SLOTS[3];
  return slots[Math.min(index, slots.length - 1)];
}

export function memberSlot(count: number, index: number): Pt {
  const slots = MEMBER_SLOTS[count] ?? MEMBER_SLOTS[4];
  return slots[Math.min(index, slots.length - 1)];
}

/**
 * Where the ticket docks on a node: clipped to the top edge of its card, so the icon and the label underneath
 * stay readable while the case "is with" that node (centered on the node, the card hid the icon).
 */
export function dockPoint(node: Pt): Pt {
  const card = node.x === PATIENT.x && node.y === PATIENT.y ? PATIENT_CARD : PARTY_CARD;
  return { x: node.x, y: node.y - card / 2 - TICKET_DOCK_GAP };
}

/** World position of a slot, or null when the slot names a party that does not exist. */
export function slotPosition(slot: HandoffSlot, partyCount: number): Pt | null {
  if (slot === 'patient') return PATIENT;
  const index = Number(slot.slice(5)) - 1;
  return index < partyCount ? partySlot(partyCount, index) : null;
}

/** Visible part of the link patient -> party: from card edge to card edge (with a small gap). */
export function linkEnds(party: Pt, partyCard = PARTY_CARD, patientCard = PATIENT_CARD): [Pt, Pt] {
  const dx = party.x - PATIENT.x;
  const dy = party.y - PATIENT.y;
  const m = Math.max(Math.abs(dx), Math.abs(dy));
  const a = (patientCard / 2 + 12) / m;
  const b = (partyCard / 2 + 12) / m;
  return [
    { x: PATIENT.x + dx * a, y: PATIENT.y + dy * a },
    { x: party.x - dx * b, y: party.y - dy * b },
  ];
}

/** Estimated text width (no DOM measurement before `ready`): average advance per character plus the tracking. */
export function textWidth(text: string, size: number, font: TextFont, spacing = 0): number {
  const advance = font === 'mono' ? 0.6 : 0.58;
  return [...text].length * size * (advance + spacing);
}

// ---------------------------------------------------------------- camera

export interface Camera {
  z: number;
  ox: number;
  oy: number;
}
export const IDENTITY: Camera = { z: 1, ox: 0, oy: 0 };

export function project(camera: Camera, p: Pt): Pt {
  return { x: p.x * camera.z + camera.ox, y: p.y * camera.z + camera.oy };
}

function lerpCamera(a: Camera, b: Camera, t: number): Camera {
  return { z: lerp(a.z, b.z, t), ox: lerp(a.ox, b.ox, t), oy: lerp(a.oy, b.oy, t) };
}

/** Where the target device of the trace sits: beside the patient card, on the side of the faulty party. */
export function targetPosition(faultParty: Pt): Pt {
  const side = faultParty.x < PATIENT.x ? -1 : 1;
  return { x: PATIENT.x + side * (PATIENT_CARD / 2 + 62), y: PATIENT.y + 50 };
}

/** The close-up of `fault`: frames the faulty party, the patient and the trace devices around FAULT_ANCHOR. */
export function faultCamera(faultParty: Pt, zoom: number): Camera {
  const target = targetPosition(faultParty);
  const xs = [faultParty.x - 100, faultParty.x + 100, PATIENT.x - PATIENT_CARD / 2, PATIENT.x + PATIENT_CARD / 2, target.x - 40, target.x + 40];
  const ys = [faultParty.y - PARTY_CARD / 2, PATIENT.y + PATIENT_CARD / 2 + LABEL_GAP + LABEL_SIZE, target.y + 40];
  const center = { x: (Math.min(...xs) + Math.max(...xs)) / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2 };
  // The requested zoom is a ceiling: the framed nodes and the patient's label must end above the queue (which
  // stays at QUEUE.maxY in the close-up), so a large `fault.zoom` never pushes the label into the queue or the caption.
  const half = (Math.max(...ys) - Math.min(...ys)) / 2;
  const z = Math.min(zoom, (QUEUE.maxY - QUEUE.glyph - FAULT_ANCHOR.y) / half);
  return { z, ox: FAULT_ANCHOR.x - center.x * z, oy: FAULT_ANCHOR.y - center.y * z };
}

// ---------------------------------------------------------------- display list

export type TextFont = 'display' | 'body' | 'mono';

export interface StrokeItem {
  kind: 'stroke';
  strokes: Pt[][];
  color: string;
  width: number;
  opacity: number;
  fill?: boolean;
}

export interface BoxItem {
  kind: 'box';
  x: number;
  y: number;
  w: number;
  h: number;
  radius: number;
  fill: string;
  border: string;
  borderWidth: number;
}

export interface TextItem {
  kind: 'text';
  text: string;
  /** Anchor point: center of the text box (`align` center), or its left/right edge at the vertical center. */
  x: number;
  y: number;
  align: 'center' | 'left' | 'right';
  size: number;
  weight: number;
  color: string;
  font: TextFont;
  spacing: number;
  mark: TextMark;
  /** Pill/chip around the text. */
  chip?: { fill: string; border: string; padX: number; padY: number; radius: number };
  /** Line struck through the text. */
  strike?: { color: string; progress: number };
  scale: number;
  rotate: number;
}

export interface ImageItem {
  kind: 'image';
  asset: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DisplayList {
  /** Links, ring, fault and trace lines (under the cards). */
  back: StrokeItem[];
  boxes: BoxItem[];
  /** Icons, queue, devices, arrows (over the cards). */
  front: StrokeItem[];
  images: ImageItem[];
  texts: TextItem[];
  /** The pencil, over everything but the caption. */
  top: StrokeItem[];
}

export type Palette = (token: string) => string;

export interface ModelInput {
  props: HandoffProps;
  frame: number;
  duration: number;
  /** Frame of the document (the dash march stays continuous across cuts). */
  absoluteFrame: number;
  /** Scene-relative first frame of a transcript word, or undefined (no narration, or outside the scene). */
  wordAt: (index: number | undefined) => number | undefined;
  color: Palette;
  /** Document frame of the scene's first frame (absoluteFrame - frame). */
  sceneStart?: number;
  /** Version of the `diagram.icon-draw` shapes (absent: 1). */
  iconVersion?: number;
}

/** Word clock for `wordAt`: transcript index -> scene-relative start frame, only inside the scene. */
export function wordClock(words: readonly { index: number; startFrame: number }[], sceneStart: number, duration: number) {
  return (index: number | undefined): number | undefined => {
    if (index === undefined) return undefined;
    const word = words.find((w) => w.index === index);
    if (!word) return undefined;
    const local = word.startFrame - sceneStart;
    return local >= 0 && local < duration ? local : undefined;
  };
}

// ---------------------------------------------------------------- bounce schedule

export interface HopTiming {
  /** Index of the hop in `props.hops`. */
  index: number;
  from: Pt;
  to: Pt;
  fromSlot: HandoffSlot;
  depart: number;
  travel: number;
  arrive: number;
}

const BASE_TRAVEL = 18;
const BASE_HOLD = 22;

/**
 * Departure, travel and arrival of every hop of a bounce scene. A hop with an
 * `atWord` inside the scene departs on that word; the others follow the
 * previous hop, each one shorter by `accelerate` (the ricochet speeds up). In
 * the document's opening scene (`sceneStart` 0) the first hop without a word is
 * already PREROLL frames under way at frame 0 (motion on the hook frame); in a
 * later scene it leaves a few frames after the cut, so the cut itself does not
 * jump.
 * Hops to a party that does not exist are skipped (the validator cannot
 * cross-check list lengths).
 */
export function hopSchedule(props: HandoffProps, wordAt: ModelInput['wordAt'], sceneStart = 0): HopTiming[] {
  const count = props.parties.length;
  const out: HopTiming[] = [];
  let slot: HandoffSlot = props.ticket.at;
  let at = slotPosition(slot, count) ?? PATIENT;
  let cursor = sceneStart === 0 ? -PREROLL : 4;
  props.hops.forEach((hop, i) => {
    const to = slotPosition(hop.to, count);
    if (!to) return;
    const k = Math.pow(props.accelerate, i);
    const travel = Math.max(8, Math.round(BASE_TRAVEL * k));
    const hold = Math.max(6, Math.round(BASE_HOLD * k));
    const depart = wordAt(hop.atWord) ?? cursor;
    out.push({ index: i, from: at, to, fromSlot: slot, depart, travel, arrive: depart + travel });
    cursor = depart + travel + hold;
    slot = hop.to;
    at = to;
  });
  return out;
}

/** Where the ticket sits at the end of the hops (before settling). */
function ticketRest(props: HandoffProps, hops: HopTiming[]): Pt {
  if (hops.length > 0) return hops[hops.length - 1].to;
  return slotPosition(props.ticket.at, props.parties.length) ?? PATIENT;
}

/** Frame the ticket starts drifting to LIMBO in a settling bounce scene. */
export function settleStart(hops: HopTiming[]): number {
  return hops.length > 0 ? hops[hops.length - 1].arrive + 10 : 4;
}
const SETTLE_FRAMES = 24;
const BADGE_ABOVE = -50;
const BADGE_BELOW = 52;
const BUBBLE_LIFE = 36;

/** Ticket position on an arc from `a` to `b` (bulging upward), progress 0..1 eased. */
function arcPoint(a: Pt, b: Pt, t: number): Pt {
  const mid = lerpPt(a, b, 0.5);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length = Math.hypot(dx, dy) || 1;
  // Perpendicular pointing up the screen, 22% of the distance.
  let nx = -dy / length;
  let ny = dx / length;
  if (ny > 0) {
    nx = -nx;
    ny = -ny;
  }
  const control = { x: mid.x + nx * length * 0.22, y: mid.y + ny * length * 0.22 };
  const u = 1 - t;
  return { x: u * u * a.x + 2 * u * t * control.x + t * t * b.x, y: u * u * a.y + 2 * u * t * control.y + t * t * b.y };
}

// ---------------------------------------------------------------- phase moments (defaults when no word is given)

interface Moments {
  circle: number;
  draw: number;
  type: number;
  oldType: number;
  strike: number;
  arrow: number;
  select: number;
  swap: number;
  solid: number;
  screen: number;
  stamp: number;
  queueExit: number;
  ring: number;
  members: number[];
}

const DRAW_FRAMES = 40;
const TYPE_STEP = 2;

function moments(props: HandoffProps, phase: HandoffPhase, duration: number, wordAt: ModelInput['wordAt']): Moments {
  const late = (share: number, min: number) => Math.max(min, Math.round(duration * share));
  const trace = props.trace;
  const draw = phase === 'trace' ? (wordAt(trace?.drawAtWord) ?? 16) : 0;
  const type = phase === 'trace' ? (wordAt(trace?.typeAtWord) ?? draw + DRAW_FRAMES) : 0;
  const oldType = 18;
  const strike = oldType + TYPE_STEP * [...(trace?.oldLabel ?? '')].length + 6;
  const select = phase === 'mismatch' ? (wordAt(trace?.selectAtWord) ?? Math.max(strike + 12, duration - 30)) : 0;
  const stamp = phase === 'fix' ? (wordAt(props.fix?.atWord) ?? late(0.66, 30)) : 0;
  const members = props.merge?.members ?? [];
  const firstMember = 24;
  const lastMember = Math.max(firstMember, Math.round(duration * 0.7));
  return {
    circle: phase === 'fault' ? (wordAt(props.fault?.circleAtWord) ?? Math.max(32, duration - 40)) : 0,
    draw,
    type,
    oldType,
    strike,
    arrow: 20,
    select,
    swap: 4,
    solid: 8,
    screen: 22,
    stamp,
    queueExit: 16,
    ring: phase === 'merge' ? (wordAt(props.merge?.ringAtWord) ?? Math.max(30, duration - 26)) : 0,
    members: members.map((member, i) =>
      phase === 'merge' ? (wordAt(member.atWord) ?? Math.round(lerp(firstMember, lastMember, members.length > 1 ? i / (members.length - 1) : 0))) : 0,
    ),
  };
}

// ---------------------------------------------------------------- the model

const PHASE_ORDER: readonly HandoffPhase[] = ['bounce', 'fault', 'trace', 'mismatch', 'fix', 'merge', 'close'];
const after = (phase: HandoffPhase, other: HandoffPhase) => PHASE_ORDER.indexOf(phase) > PHASE_ORDER.indexOf(other);

/** Parses "HH:MM" into minutes; null when the text is not a clock. */
export function parseClock(text: string): number | null {
  const match = /^(\d{2}):(\d{2})$/.exec(text);
  if (!match) return null;
  const h = Number(match[1]);
  const m = Number(match[2]);
  return h < 24 && m < 60 ? h * 60 + m : null;
}

export function formatClock(minutes: number): string {
  const m = ((minutes % 1440) + 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}

/** Clock text at `frame`: advances minute by minute from `from` to `to` over the scene; an invalid pair stays at `from`. */
export function clockText(clock: { from: string; to: string }, frame: number, duration: number): string {
  const a = parseClock(clock.from);
  const b = parseClock(clock.to);
  if (a === null || b === null || b < a) return clock.from;
  const t = duration <= 1 ? 1 : clamp(frame / (duration - 1), 0, 1);
  return formatClock(a + Math.floor((b - a) * t + 1e-9));
}

/** Frame the k-th new person (k from 0) joins the queue in a scene. */
export function queueJoinFrame(k: number, added: number, duration: number): number {
  return Math.round(6 + ((k + 1) / added) * Math.max(1, duration - 30));
}

/** The display list of one frame. */
export function handoffModel(input: ModelInput): DisplayList {
  const { props, frame: f, duration: D, absoluteFrame, wordAt, color } = input;
  const phase = props.phase;
  const out: DisplayList = { back: [], boxes: [], front: [], images: [], texts: [], top: [] };
  const bg = color(props.background);
  const fg = color('fg');
  const accent = color('accent');
  const accentHi = color('accentHi');
  const gray = color('gray600');
  const light = color('lightGray');
  const muted = color('muted');
  const graphite = color('graphite');
  const dim = (hex: string, b: number) => (b >= 1 ? hex : mixHex(bg, hex, b));
  const cardFill = mixHex(bg, fg, 0.045);
  const strokesAt = (name: string, cx: number, cy: number, size: number) => iconAt(name, cx, cy, size, input.iconVersion);
  const cardBorder = mixHex(bg, fg, 0.16);
  const m = moments(props, phase, D, wordAt);
  const count = props.parties.length;
  const faultIndex = props.fault ? Number(props.fault.party.slice(5)) - 1 : -1;
  const faultParty = faultIndex >= 0 && faultIndex < count ? partySlot(count, faultIndex) : null;
  const blamedIndex = props.trace ? Number(props.trace.blamed.slice(5)) - 1 : -1;
  const roleOf = (b: number): TextMark['role'] => (b < 1 ? 'decorative' : undefined);

  // ---- camera
  let camera = IDENTITY;
  if (faultParty && props.fault) {
    const close = faultCamera(faultParty, props.fault.zoom);
    if (phase === 'fault') camera = lerpCamera(IDENTITY, close, ease(f, 4, 24));
    else if (phase === 'trace') camera = close;
    else if (phase === 'mismatch') camera = lerpCamera(close, IDENTITY, ease(f, 0, 20));
  }
  const P = (p: Pt) => project(camera, p);
  const z = camera.z;

  // ---- brightness of the nodes and of the ticket
  let nodeB = 1;
  if (phase === 'fault') nodeB = lerp(1, 0.4, ramp(f, 0, 10));
  else if (phase === 'trace' || phase === 'mismatch') nodeB = 0.4;
  else if (phase === 'fix') nodeB = lerp(0.4, 1, ramp(f, 0, 10));
  const blamedB = phase === 'mismatch' ? lerp(0.4, 1, ramp(f, 6, 10)) : nodeB;
  const partyB = (i: number) => (i !== blamedIndex ? nodeB : phase === 'mismatch' ? blamedB : phase === 'fix' ? 1 : nodeB);
  // Close-up: what is not on the faulty link (the other parties, their links, the ticket) fades away while the
  // camera moves in, and comes back while it moves out (mismatch), so nothing overlaps the overline or the link.
  const away = phase === 'fault' ? ramp(f, 0, 12) : phase === 'trace' ? 1 : phase === 'mismatch' ? 1 - ramp(f, 0, 16) : 0;
  const keep = (b: number) => b * (1 - away);

  // ---- line color: problem gray until the fix turns the brand on
  const colorT = phase === 'fix' ? ramp(f, m.stamp, 10) : after(phase, 'fix') ? 1 : 0;
  const lineColor = mixHex(gray, accent, colorT);

  // ---- merge / close geometry of the parties
  const members = props.merge?.members ?? [];
  const slide = phase === 'merge' ? ease(f, 4, 18) : phase === 'close' ? 1 : 0;
  const collapse = phase === 'close' ? ease(f, 0, 14) : 0;
  const toCenter = (p: Pt) => lerpPt(p, PATIENT, collapse);
  const partyAt = (i: number): Pt => {
    const home = partySlot(count, i);
    if (slide === 0 || members.length === 0) return home;
    return toCenter(lerpPt(home, memberSlot(members.length, Math.min(i, members.length - 1)), slide));
  };
  const memberLight = (i: number) => (phase === 'close' ? 1 : phase === 'merge' ? (f >= m.members[i] ? 1 : 0) : 0);
  const extraGrow = (i: number) => (phase === 'close' ? 1 : phase === 'merge' ? ease(f, m.members[i], 12) : 0);
  const shrink = 1 - collapse;

  // ---- links patient <-> parties (and extra members)
  const linkItems: StrokeItem[] = [];
  const pushLink = (party: Pt, isFault: boolean, grow = 1, presence = 1) => {
    if (grow <= 0) return;
    const [a, b0] = linkEnds(party, PARTY_CARD, PATIENT_CARD);
    const b = lerpPt(a, b0, grow);
    const A = P(a);
    const B = P(b);
    const opacity = phase === 'close' ? shrink : 1;
    const drawn = phase === 'fault' ? ramp(f, 14, 12) : 1;
    const solid = phase === 'fix' ? ramp(f, m.solid, 14) : 0;
    // Before the dashes appear and once the repair and the brand color are complete, the faulty link is an
    // ordinary link: the display list then equals the neighbouring phase's (continuity across the cut).
    const plain = drawn === 0 || (solid >= 1 && colorT >= 1);
    if (plain || !isFault || !faultParty || !(phase === 'fault' || phase === 'trace' || phase === 'mismatch' || phase === 'fix')) {
      linkItems.push({ kind: 'stroke', strokes: [[A, B]], color: dim(lineColor, (nodeB < 1 ? Math.max(nodeB, 0.55) : 1) * presence), width: LINK_WIDTH * z, opacity });
      return;
    }
    // The faulty link: solid ends, a dashed accent middle (marching with the document frame, continuous across cuts).
    const seg = [a, b];
    const length = polylineLength(seg);
    const s0 = 0.2 * length;
    const s1 = 0.8 * length;
    const ends = [truncatePolyline(seg, s0), [pointOnPolyline(seg, s1), b]].map((s) => s.map((p) => P({ x: p.x, y: p.y })));
    linkItems.push({ kind: 'stroke', strokes: ends, color: dim(lineColor, Math.max(nodeB, 0.55)), width: LINK_WIDTH * z, opacity: 1 });
    const middle = [pointOnPolyline(seg, s0), pointOnPolyline(seg, s1)].map((p) => P({ x: p.x, y: p.y }));
    const midLength = polylineLength(middle);
    const dash = 16 * z;
    const gap = 12 * z;
    const period = dash + gap;
    const shift = ((absoluteFrame * 1.2 * z) % period + period) % period;
    // Dash march: start the pattern `shift` before the segment and keep the dashes inside it.
    const extended = [{ x: middle[0].x - ((middle[1].x - middle[0].x) / midLength) * shift, y: middle[0].y - ((middle[1].y - middle[0].y) / midLength) * shift }, middle[1]];
    const dashes = dashPolyline(extended, dash, gap, (midLength + shift) * drawn)
      .map((d) => d.filter((p) => (p.x - middle[0].x) * (middle[1].x - middle[0].x) + (p.y - middle[0].y) * (middle[1].y - middle[0].y) >= 0))
      .filter((d) => d.length >= 2);
    if (solid < 1) linkItems.push({ kind: 'stroke', strokes: dashes, color: accent, width: 6 * z, opacity: 1 });
    if (solid > 0) {
      const fixed = truncatePolyline(middle, midLength * solid);
      linkItems.push({ kind: 'stroke', strokes: [fixed], color: mixHex(light, accent, colorT), width: 6 * z, opacity: 1 });
    }
  };
  props.parties.forEach((_, i) => {
    if (i === faultIndex || away < 0.94) pushLink(partyAt(i), i === faultIndex, 1, i === faultIndex ? 1 : 1 - away);
  });
  if (phase === 'merge' || phase === 'close') {
    for (let i = count; i < members.length; i++) pushLink(toCenter(memberSlot(members.length, i)), false, extraGrow(i));
  }
  out.back.push(...linkItems);

  // ---- ring of the team
  if (members.length > 0 && (phase === 'merge' || phase === 'close')) {
    const slots = MEMBER_SLOTS[members.length] ?? MEMBER_SLOTS[4];
    // An ellipse through the member slots (around their centroid).
    const cx = slots.reduce((sum, s) => sum + s.x, 0) / slots.length;
    const cy = slots.reduce((sum, s) => sum + s.y, 0) / slots.length;
    const rx = Math.max(...slots.map((s) => Math.abs(s.x - cx))) * Math.SQRT2;
    const ry = Math.max(120, Math.max(...slots.map((s) => Math.abs(s.y - cy))) * Math.SQRT2);
    const ring = ellipsePoints(cx, cy, rx, ry, -Math.PI / 2, Math.PI * 2, 96).map((p) => toCenter(p));
    const progress = phase === 'merge' ? ease(f, m.ring, 18) : 1;
    if (progress > 0) out.back.push({ kind: 'stroke', strokes: [truncatePolyline(ring, polylineLength(ring) * progress)], color: accent, width: 5, opacity: phase === 'close' ? shrink : 1 });
  }

  // ---- fault circle (drawn by hand around the dashed middle)
  if (faultParty && (phase === 'fault' || phase === 'trace' || phase === 'mismatch' || phase === 'fix')) {
    const [a, b] = linkEnds(faultParty);
    const mid = lerpPt(a, b, 0.5);
    const progress = phase === 'fault' ? ease(f, m.circle, 14) : 1;
    const opacity = phase === 'fix' ? 1 - ramp(f, 0, 10) : 1;
    if (progress > 0 && opacity > 0) {
      const angle = Math.atan2(b.y - a.y, b.x - a.x);
      const loop = ellipsePoints(0, 0, 72, 46, -Math.PI * 0.9, Math.PI * 2.15, 64).map((p) => ({
        x: mid.x + p.x * Math.cos(angle) - p.y * Math.sin(angle),
        y: mid.y + p.x * Math.sin(angle) + p.y * Math.cos(angle),
      }));
      const hand = jitter(loop, 3, 'flow.handoff.circle').map(P);
      out.back.push({ kind: 'stroke', strokes: [truncatePolyline(hand, polylineLength(hand) * progress)], color: accentHi, width: 5 * z, opacity });
    }
  }

  // ---- trace line (router -> link -> target device -> readout)
  const traceOn = props.trace && faultParty && (phase === 'trace' || phase === 'mismatch' || phase === 'fix' || phase === 'merge');
  const exitT = phase === 'merge' ? ramp(f, 0, 12) : 0;
  if (traceOn && props.trace && faultParty) {
    const [a, b] = linkEnds(faultParty);
    const device = lerpPt(a, b, 0.5);
    const target = targetPosition(faultParty);
    const world = [device, lerpPt(a, b, 0.1), { x: target.x, y: target.y - 40 }];
    const screen = world.map(P);
    const targetBottom = P({ x: target.x, y: target.y + 40 });
    const path = [...screen, targetBottom, { x: READOUT.newX, y: READOUT.y - 34 }];
    const progress = phase === 'trace' ? ramp(f, m.draw, DRAW_FRAMES) : 1;
    const length = polylineLength(path);
    if (progress > 0 && exitT < 1) {
      out.back.push({ kind: 'stroke', strokes: [truncatePolyline(path, length * progress)], color: accentHi, width: 5, opacity: 1 - exitT });
    }
    if (phase === 'trace' && progress > 0) {
      const visible = f <= m.draw + DRAW_FRAMES + 6 ? 1 : 1 - ramp(f, m.draw + DRAW_FRAMES + 6, 6);
      if (visible > 0) {
        const tip = pointOnPolyline(path, length * progress);
        for (const shape of pencilShapes(tip, 150, -58)) {
          const tone = shape.part === 'lead' ? light : shape.part === 'band' ? muted : shape.part === 'eraser' ? accentHi : shape.part === 'wood' ? mixHex(light, fg, 0.5) : light;
          out.top.push({ kind: 'stroke', strokes: [[...shape.points, shape.points[0]]], color: tone, width: 3, opacity: visible, fill: shape.part === 'lead' });
        }
      }
    }
    // Devices: the one in the middle of the link and the patient's own, with its cable.
    const devices = phase === 'trace' ? ramp(f, 0, 14) : 1;
    if (devices > 0 && exitT < 1) {
      const size = 62 * z;
      const d = P(device);
      const t = P(target);
      out.boxes.push({ kind: 'box', x: d.x - size * 0.62, y: d.y - size * 0.62, w: size * 1.24, h: size * 1.24, radius: 16 * z, fill: cardFill, border: dim(cardBorder, 1 - exitT), borderWidth: 3 });
      out.front.push({ kind: 'stroke', strokes: strokesAt(props.trace.device, d.x, d.y, size), color: light, width: 4 * z, opacity: devices * (1 - exitT) });
      out.front.push({ kind: 'stroke', strokes: strokesAt(props.trace.target, t.x, t.y, size), color: light, width: 4 * z, opacity: devices * (1 - exitT) });
      const side = faultParty.x < PATIENT.x ? -1 : 1;
      out.front.push({ kind: 'stroke', strokes: [[P({ x: target.x - side * 34, y: target.y }), P({ x: PATIENT.x + side * (PATIENT_CARD / 2), y: target.y })]], color: light, width: 4 * z, opacity: devices * (1 - exitT) });
    }
  }

  // ---- nodes: patient and parties (or team members)
  const nodeBox = (c: Pt, size: number, b: number, scale: number, border: string, borderWidth: number, presence = 1) => {
    const s = size * z * scale;
    const p = P(c);
    out.boxes.push({ kind: 'box', x: p.x - s / 2, y: p.y - s / 2, w: s, h: s, radius: CARD_RADIUS * z * scale, fill: dim(cardFill, presence), border: dim(border, b * presence), borderWidth });
  };
  const nodeLabel = (c: Pt, size: number, text: string, b: number, mark: TextMark, scale: number, sub?: { text: string; mark: TextMark }) => {
    const p = P({ x: c.x, y: c.y + (size * scale) / 2 + LABEL_GAP + LABEL_SIZE / 2 });
    const fontSize = LABEL_SIZE * z * scale;
    const width = textWidth(text.toUpperCase(), fontSize, 'display', 0.08);
    // A label pushed out of the conservative area by the close-up is not drawn (it is fading backdrop there, not
    // content); otherwise the layout lint would block a delivery for a word nobody needs to read in that frame.
    if (p.x - width / 2 < 70 || p.x + width / 2 > 880 || p.y < 200 || p.y > 1380) return;
    out.texts.push({ kind: 'text', text: text.toUpperCase(), x: p.x, y: p.y, align: 'center', size: fontSize, weight: 600, color: dim(fg, b), font: 'display', spacing: 0.08, mark: { ...mark, maxLines: 1, role: roleOf(b) }, scale: 1, rotate: 0 });
    if (sub) out.texts.push({ kind: 'text', text: sub.text, x: p.x, y: p.y + 41 * z * scale, align: 'center', size: 32 * z * scale, weight: 500, color: dim(accentHi, b), font: 'display', spacing: 0.02, mark: { ...sub.mark, maxLines: 1, role: roleOf(b) }, scale: 1, rotate: 0 });
  };
  const hops = phase === 'bounce' ? hopSchedule(props, wordAt, input.sceneStart ?? absoluteFrame - f) : [];
  const pulse = (c: Pt) => {
    let s = 1;
    for (const hop of hops) if (hop.to === c && f >= hop.arrive && f < hop.arrive + 12) s = 1 + 0.06 * Math.sin((Math.PI * (f - hop.arrive)) / 12);
    return s;
  };

  // patient
  {
    const s = shrink * pulse(PATIENT);
    if (s > 0.02) {
      nodeBox(PATIENT, PATIENT_CARD, nodeB, s, mixHex(cardBorder, accent, colorT), 3);
      const p = P(PATIENT);
      const iconSize = PATIENT_ICON * z * s;
      out.front.push({ kind: 'stroke', strokes: strokesAt(props.patient.icon, p.x, p.y, iconSize), color: dim(light, nodeB), width: ICON_STROKE * z * s, opacity: 1 });
      if (props.patient.icon === 'register') {
        const lit = phase === 'fix' ? ramp(f, m.screen, 8) : after(phase, 'fix') ? 1 : 0;
        const k = iconSize / 100;
        const x0 = p.x - iconSize / 2 + REGISTER_SCREEN.x * k;
        const y0 = p.y - iconSize / 2 + REGISTER_SCREEN.y * k;
        const screen = roundedRectPoints(x0, y0, REGISTER_SCREEN.w * k, REGISTER_SCREEN.h * k, 2 * k, 3);
        out.front.push({ kind: 'stroke', strokes: [screen], color: dim(mixHex(gray, fg, lit), nodeB), width: 0, opacity: 1, fill: true });
      }
      if (props.patient.status && (phase === 'bounce' || phase === 'fault' || phase === 'trace' || phase === 'mismatch' || phase === 'fix')) {
        const gone = phase === 'fix' ? ease(f, m.screen, 8) : 0;
        if (gone < 1) {
          const at = P({ x: PATIENT.x + PATIENT_CARD / 2 - 6, y: PATIENT.y - PATIENT_CARD / 2 + 4 });
          out.texts.push({
            kind: 'text', text: props.patient.status.toUpperCase(), x: at.x, y: at.y, align: 'center', size: 26 * z, weight: 700, color: dim(fg, nodeB), font: 'display', spacing: 0.06,
            mark: { prop: '/patient/status', maxLines: 1, role: nodeB < 1 ? 'decorative' : 'secondary' },
            chip: { fill: dim(gray, nodeB), border: dim(gray, nodeB), padX: 12, padY: 4, radius: 10 }, scale: 1 - gone, rotate: -6,
          });
        }
      }
      nodeLabel(PATIENT, PATIENT_CARD, props.patient.label, nodeB * shrink, { prop: '/patient/label' }, s);
    }
  }

  // parties (and, in merge/close, the team members that take their places)
  props.parties.forEach((party, i) => {
    const c = partyAt(i);
    const involved = i === faultIndex;
    const presence = involved ? 1 : 1 - away;
    const b = partyB(i) * presence;
    const s = pulse(partySlot(count, i)) * shrink;
    if (s <= 0.02 || presence < 0.06) return;
    const lit = i < members.length ? memberLight(i) : 0;
    const memberPop = phase === 'merge' && lit ? pop(f, m.members[i], 0.7) : 1;
    nodeBox(c, PARTY_CARD, b / presence, s * (lit ? memberPop : 1), lit ? accent : mixHex(cardBorder, accent, colorT), lit ? 4 : 3, presence);
    const icon = lit && members[i].icon ? members[i].icon! : party.icon;
    const p = P(c);
    out.front.push({ kind: 'stroke', strokes: strokesAt(icon, p.x, p.y, PARTY_ICON * z * s * (lit ? memberPop : 1)), color: dim(light, b), width: ICON_STROKE * z * s, opacity: 1 });
    if (lit) {
      const member = members[i];
      nodeLabel(c, PARTY_CARD, member.label, shrink, { prop: `/merge/members/${i}/label` }, memberPop * shrink, member.sub ? { text: member.sub, mark: { prop: `/merge/members/${i}/sub` } } : undefined);
    } else {
      const fade = phase === 'merge' ? 1 - ramp(f, 0, 8) : 1;
      if (fade > 0) nodeLabel(c, PARTY_CARD, party.label, b * fade, { prop: `/parties/${i}/label` }, s);
    }
  });

  // extra team members (more members than parties) grow from the patient
  if (phase === 'merge' || phase === 'close') {
    for (let i = count; i < members.length; i++) {
      const grow = extraGrow(i) * shrink;
      if (grow <= 0.02) continue;
      const c = toCenter(lerpPt(PATIENT, memberSlot(members.length, i), extraGrow(i)));
      nodeBox(c, PARTY_CARD, 1, grow, accent, 3);
      const p = P(c);
      out.front.push({ kind: 'stroke', strokes: strokesAt(members[i].icon ?? 'user', p.x, p.y, PARTY_ICON * grow), color: light, width: ICON_STROKE * grow, opacity: 1 });
      if (memberLight(i)) {
        const member = members[i];
        nodeLabel(c, PARTY_CARD, member.label, shrink, { prop: `/merge/members/${i}/label` }, phase === 'merge' ? pop(f, m.members[i], 0.7) : grow, member.sub ? { text: member.sub, mark: { prop: `/merge/members/${i}/sub` } } : undefined);
      }
    }
  }

  // ---- queue under the patient
  {
    let people = 0;
    let entering: (k: number) => number = () => 1;
    let exitX: (k: number) => number = () => 0;
    const q = props.queue;
    if (phase === 'bounce' || phase === 'fault' || phase === 'trace' || phase === 'mismatch') {
      const added = Math.max(0, q.to - q.from);
      people = q.from + added;
      entering = (k) => (k < q.from ? 1 : pop(f, queueJoinFrame(k - q.from, added, D), 0));
    } else if (phase === 'fix') {
      people = q.from;
      exitX = (k) => 820 * ease(f, m.queueExit + (q.from - 1 - k) * 3, 18);
    }
    const strokes: Pt[][] = [];
    // The close-up zooms the stage, but the queue only follows the patient sideways and stays at most QUEUE.maxZoom
    // times larger, under QUEUE.maxY: zoomed with the stage it slid under the caption and past the right margin.
    const qz = Math.min(z, QUEUE.maxZoom);
    const base = P({ x: PATIENT.x, y: PATIENT.y + QUEUE.dy });
    const qy = Math.min(base.y, QUEUE.maxY);
    for (let k = 0; k < people; k++) {
      const scale = entering(k);
      if (scale <= 0.02) continue;
      // Fixed places (the line grows to the right, a newcomer never shifts the others), so a cut does not move the queue.
      const at = { x: base.x + (k - 2) * QUEUE.spacing * qz + exitX(k), y: qy };
      if (at.x - QUEUE.glyph / 2 > 1080) continue;
      strokes.push(...strokesAt('user', at.x, at.y, QUEUE.glyph * qz * scale));
    }
    if (strokes.length > 0) out.front.push({ kind: 'stroke', strokes, color: dim(muted, Math.max(nodeB, 0.55)), width: 4 * qz, opacity: 1 });
  }

  // ---- ticket (and the reopen counter, and the fix stamp)
  {
    let at: Pt = LIMBO;
    let scale = 1;
    let tilt = 0;
    let b = nodeB;
    let bubble: { text: string; slot: Pt; start: number; mark: string } | null = null;
    let reopened = props.reopened ? props.reopened.from : 0;
    // The reopen badge sits above a docked ticket (below, it would cover the node's icon) and below it in limbo
    // (above, it would touch the top party's label); it moves with the settle drift, so no cut makes it jump.
    let badgeDy = BADGE_BELOW;
    if (phase === 'bounce') {
      badgeDy = BADGE_ABOVE;
      b = 1;
      at = dockPoint(ticketRest(props, hops));
      for (const hop of hops) {
        if (f < hop.depart) {
          at = dockPoint(hop.from);
          break;
        }
        if (f < hop.arrive) {
          at = arcPoint(dockPoint(hop.from), dockPoint(hop.to), ease(f, hop.depart, hop.travel));
          break;
        }
        at = dockPoint(hop.to);
        scale = pop(f, hop.arrive, 1.14);
      }
      if (hops.length === 0) at = dockPoint(slotPosition(props.ticket.at, count) ?? PATIENT);
      // Only the latest hop speaks: its bubble lives from the departure until the next departure or BUBBLE_LIFE
      // frames after the arrival, so a scene that ends calmly ends without a bubble (the next scene starts without one).
      hops.forEach((hop, i) => {
        if (f < hop.depart) return;
        const say = props.hops[hop.index].say;
        const until = Math.min(i + 1 < hops.length ? hops[i + 1].depart : Infinity, hop.arrive + BUBBLE_LIFE);
        bubble = say && f < until ? { text: say, slot: hop.from, start: hop.depart, mark: `/hops/${hop.index}/say` } : null;
      });
      if (props.reopened && hops.length > 0) {
        const departed = hops.filter((hop) => f >= hop.depart).length;
        reopened = props.reopened.from + Math.floor(((props.reopened.to - props.reopened.from) * departed) / hops.length);
      }
      if (props.settle) {
        const start = settleStart(hops);
        const t = ease(f, start, SETTLE_FRAMES);
        if (t > 0) {
          at = lerpPt(at, LIMBO, t);
          badgeDy = lerp(BADGE_ABOVE, BADGE_BELOW, t);
          tilt = -7 * t;
          bubble = null;
        }
      }
    } else if (phase === 'fault' || phase === 'trace' || phase === 'mismatch' || phase === 'fix') {
      tilt = -7;
      b = phase === 'fault' ? lerp(1, 0.4, ramp(f, 0, 10)) : nodeB;
      if (props.reopened) reopened = props.reopened.to;
    } else if (phase === 'merge') {
      const t = ease(f, 0, 14);
      at = lerpPt(LIMBO, PATIENT, t);
      scale = 1 - t;
      tilt = -7 * (1 - t);
      b = 1;
      if (props.reopened) reopened = props.reopened.to;
    } else {
      scale = 0;
    }
    b = keep(b);
    if (scale > 0.02 && b >= 0.06) {
      // The card stays inside the conservative side margins even when it docks on a side node.
      const raw = P(at);
      const half = ((textWidth(props.ticket.text.toUpperCase(), 32 * z, 'display', 0.04) + 44 * z) / 2) * Math.max(1, scale) + 6;
      const p = { x: clamp(raw.x, 70 + half, 880 - half), y: raw.y };
      const size = 32 * z;
      const role = b < 1 ? ('decorative' as const) : undefined;
      out.texts.push({
        kind: 'text', text: props.ticket.text.toUpperCase(), x: p.x, y: p.y, align: 'center', size, weight: 600, color: dim(fg, b), font: 'display', spacing: 0.04,
        mark: { prop: '/ticket/text', maxLines: 1, role }, chip: { fill: dim(graphite, b), border: dim(mixHex(gray, accent, colorT), b), padX: 22 * z, padY: 12 * z, radius: 14 * z }, scale, rotate: tilt,
      });
      if (reopened > 0) {
        const q = P({ x: at.x + 40, y: at.y + badgeDy });
        out.texts.push({
          kind: 'text', text: `${props.ticket.reopenedLabel.toUpperCase()} ×${reopened}`, x: q.x, y: q.y, align: 'center', size: 26 * z, weight: 700, color: dim(fg, b), font: 'display', spacing: 0.06,
          mark: { prop: '/ticket/reopenedLabel', maxLines: 1, role: b < 1 ? 'decorative' : 'secondary' }, chip: { fill: dim(gray, b), border: dim(gray, b), padX: 12 * z, padY: 4 * z, radius: 10 * z }, scale, rotate: tilt,
        });
      }
      const stampShown = phase === 'fix' ? f >= m.stamp : false;
      if (stampShown && props.fix) {
        const q = P({ x: at.x + 18, y: at.y - 6 });
        out.texts.push({
          kind: 'text', text: props.fix.stamp.toUpperCase(), x: q.x, y: q.y, align: 'center', size: 40, weight: 800, color: fg, font: 'display', spacing: 0.08,
          mark: { prop: '/fix/stamp', maxLines: 1 }, chip: { fill: accent, border: accent, padX: 20, padY: 8, radius: 12 }, scale: pop(f, m.stamp, 1.7), rotate: -10,
        });
      }
    }
    if (phase === 'merge' && props.fix) {
      const t = ease(f, 0, 14);
      if (t < 0.98) {
        const at2 = lerpPt({ x: LIMBO.x + 18, y: LIMBO.y - 6 }, PATIENT, t);
        out.texts.push({
          kind: 'text', text: props.fix.stamp.toUpperCase(), x: at2.x, y: at2.y, align: 'center', size: 40, weight: 800, color: fg, font: 'display', spacing: 0.08,
          mark: { prop: '/fix/stamp', maxLines: 1 }, chip: { fill: accent, border: accent, padX: 20, padY: 8, radius: 12 }, scale: 1 - t, rotate: -10,
        });
      }
    }
    // Speech bubble of whoever is sending the ticket away (only the latest one).
    const said = bubble as { text: string; slot: Pt; start: number; mark: string } | null;
    if (said) {
      const size = 32;
      const width = textWidth(said.text, size, 'body') + 44;
      const anchor = bubbleAnchor(said.slot, width);
      out.texts.push({
        kind: 'text', text: said.text, x: anchor.x, y: anchor.y, align: 'center', size, weight: 500, color: fg, font: 'body', spacing: 0,
        mark: { prop: said.mark, maxLines: 1 }, chip: { fill: graphite, border: light, padX: 22, padY: 10, radius: 26 }, scale: pop(f, said.start, 0.75), rotate: 0,
      });
    }
  }

  // ---- readout: new and old values (screen-anchored)
  if (props.trace && faultParty && (phase === 'trace' || phase === 'mismatch' || phase === 'fix' || phase === 'merge')) {
    const fade = 1 - exitT;
    const chip = (b: number, edge: string) => ({ fill: dim(graphite, b), border: dim(edge, b), padX: 22, padY: 10, radius: 14 });
    const newChars = phase === 'trace' ? Math.floor(ramp(f, m.type, TYPE_STEP * [...props.trace.newLabel].length) * [...props.trace.newLabel].length + 1e-9) : [...props.trace.newLabel].length;
    if ((phase !== 'trace' || f >= m.type) && fade > 0) {
      out.texts.push({
        kind: 'text', text: [...props.trace.newLabel].slice(0, Math.max(newChars, 0)).join('') || ' ', x: READOUT.newX, y: READOUT.y + 30 * exitT, align: 'center', size: MONO_SIZE, weight: 500, color: dim(fg, fade), font: 'mono', spacing: 0,
        mark: { prop: '/trace/newLabel', maxLines: 1, role: fade < 1 ? 'decorative' : undefined }, chip: chip(fade, accentHi), scale: phase === 'trace' ? pop(f, m.type, 0.8) : 1, rotate: 0,
      });
    }
    if (phase !== 'trace' && fade > 0) {
      // mismatch: the old value is typed, struck and selected; fix: it is erased and replaced by the new one.
      const old = [...props.trace.oldLabel];
      const fresh = [...props.trace.newLabel];
      let text = props.trace.oldLabel;
      let tone = muted;
      let strike = 0;
      if (phase === 'mismatch') {
        text = old.slice(0, Math.floor(ramp(f, m.oldType, TYPE_STEP * old.length) * old.length + 1e-9)).join('');
        strike = ramp(f, m.strike, 8);
      } else if (phase === 'fix') {
        const erased = Math.floor(ramp(f, m.swap, old.length) * old.length + 1e-9);
        const typed = Math.floor(ramp(f, m.swap + old.length, fresh.length) * fresh.length + 1e-9);
        text = erased < old.length ? old.slice(0, old.length - erased).join('') : fresh.slice(0, typed).join('');
        tone = erased < old.length ? muted : fg;
        strike = f < m.swap ? 1 : 0;
      } else {
        text = props.trace.newLabel;
        tone = fg;
      }
      if (phase !== 'mismatch' || f >= m.oldType) {
        out.texts.push({
          kind: 'text', text: text || ' ', x: READOUT.oldX, y: READOUT.y + 30 * exitT, align: 'center', size: MONO_SIZE, weight: 500, color: dim(tone, fade), font: 'mono', spacing: 0,
          mark: { prop: '/trace/oldLabel', maxLines: 1, role: fade < 1 ? 'decorative' : undefined }, chip: chip(fade, tone === fg ? accentHi : gray),
          strike: strike > 0 ? { color: muted, progress: strike } : undefined, scale: phase === 'mismatch' ? pop(f, m.oldType, 0.8) : 1, rotate: 0,
        });
      }
    }
    // mismatch: the blamed party points at the old value, and the selection snaps onto it.
    if ((phase === 'mismatch' || phase === 'fix') && blamedIndex >= 0 && blamedIndex < count) {
      const gone = phase === 'fix' ? ramp(f, 0, 10) : 0;
      const from = P(partySlot(count, blamedIndex));
      const start = { x: from.x + (PARTY_CARD / 2) * z * 0.8, y: from.y + (PARTY_CARD / 2) * z * 0.8 };
      const end = { x: READOUT.oldX, y: READOUT.y - 40 };
      const control = { x: Math.max(start.x, end.x) + 40, y: (start.y + end.y) / 2 };
      const curve = quadraticPoints(start, control, end, 40);
      const progress = phase === 'mismatch' ? ease(f, m.arrow, 24) : 1;
      if (progress > 0 && gone < 1) {
        const drawn = truncatePolyline(curve, polylineLength(curve) * progress);
        const tip = pointOnPolyline(curve, polylineLength(curve) * progress);
        out.front.push({ kind: 'stroke', strokes: [drawn, arrowWings(tip, 24)], color: accentHi, width: 5, opacity: 1 - gone });
      }
      const select = phase === 'mismatch' ? (f >= m.select ? pop(f, m.select, 1.35) : 0) : 1;
      if (select > 0 && gone < 1) {
        const w = textWidth(props.trace.oldLabel, MONO_SIZE, 'mono') + 44 + 24;
        const h = MONO_SIZE + 20 + 24;
        const cx = READOUT.oldX;
        const cy = READOUT.y;
        const box = roundedRectPoints(cx - (w * select) / 2, cy - (h * select) / 2, w * select, h * select, 4, 2);
        const handles = [
          [cx - (w * select) / 2, cy - (h * select) / 2],
          [cx + (w * select) / 2, cy - (h * select) / 2],
          [cx + (w * select) / 2, cy + (h * select) / 2],
          [cx - (w * select) / 2, cy + (h * select) / 2],
        ].map(([x, y]) => roundedRectPoints(x - 7, y - 7, 14, 14, 2, 2));
        out.front.push({ kind: 'stroke', strokes: [[...box, box[0]]], color: accentHi, width: 3, opacity: 1 - gone });
        out.front.push({ kind: 'stroke', strokes: handles, color: accentHi, width: 0, opacity: 1 - gone, fill: true });
      }
    }
  }

  // ---- clock (screen corner)
  if (props.clock && phase !== 'close') {
    const fade = phase === 'merge' ? 1 - ramp(f, 0, 10) : 1;
    if (fade > 0) {
      const text = phase === 'bounce' || phase === 'fault' || phase === 'trace' || phase === 'mismatch' ? clockText(props.clock, f, D) : props.clock.to;
      const width = textWidth(text, CLOCK.size, 'mono');
      const iconX = CLOCK.right - width - 34;
      const tone = dim(light, fade);
      const dial = ellipsePoints(iconX, CLOCK.y, 17, 17, -Math.PI / 2, Math.PI * 2, 32);
      const minutes = parseClock(text) ?? 0;
      const hand = (minutes % 60) / 60;
      out.front.push({
        kind: 'stroke',
        strokes: [dial, [{ x: iconX, y: CLOCK.y }, { x: iconX + 11 * Math.sin(hand * Math.PI * 2), y: CLOCK.y - 11 * Math.cos(hand * Math.PI * 2) }], [{ x: iconX, y: CLOCK.y }, { x: iconX, y: CLOCK.y - 7 }]],
        color: tone, width: 4, opacity: 1,
      });
      out.texts.push({ kind: 'text', text, x: CLOCK.right, y: CLOCK.y, align: 'right', size: CLOCK.size, weight: 500, color: dim(fg, fade), font: 'mono', spacing: 0, mark: { prop: '/clock/from', maxLines: 1, role: fade < 1 ? 'decorative' : 'secondary' }, scale: 1, rotate: 0 });
    }
  }

  // ---- brand lockup (close)
  if (phase === 'close' && props.close) {
    const enter = ease(f, 8, 16);
    // The lockup is sized from the site header (symbol, LOTUS over SQUAD) and shrinks as a whole when a longer
    // word would cross the conservative box (x 70..880, 740 px kept for the lockup): the estimate counts the
    // tracking after the last letter, which the browser also draws, so the measured text never sits past x 880.
    const natural = 226 + 36 + textWidth(props.close.word.toUpperCase(), 110, 'display', 0.28) + 110 * 0.28;
    const k = Math.min(1, LOCKUP_MAX_WIDTH / natural);
    const symbolH = 200 * k;
    const symbolW = 226 * k;
    const wordSize = 110 * k;
    const subSize = 66 * k;
    const total = natural * k;
    const left = 475 - total / 2;
    const cy = 800;
    if (enter > 0) {
      const s = pop(f, 8, 0.9);
      out.images.push({ kind: 'image', asset: props.close.logo, x: left + (symbolW * (1 - s)) / 2, y: cy - (symbolH * s) / 2, w: symbolW * s, h: symbolH * s });
      const textLeft = left + symbolW + 36 * k + 40 * (1 - enter);
      // Entrances slide; the colors never fade (a half-faded color is a contrast error in the layout lint).
      out.texts.push({ kind: 'text', text: props.close.word.toUpperCase(), x: textLeft, y: cy - 34 * k, align: 'left', size: wordSize, weight: 600, color: fg, font: 'display', spacing: 0.28, mark: { prop: '/close/word', maxLines: 1 }, scale: 1, rotate: 0 });
      if (props.close.sub) {
        out.texts.push({ kind: 'text', text: props.close.sub.toUpperCase(), x: textLeft + 4 * k, y: cy + 62 * k, align: 'left', size: subSize, weight: 500, color: accent, font: 'display', spacing: 0.62,
          // Part of the logo lockup (accent on black ~3:1, the brand's own rule for its wordmark): measured as artwork,
          // like the symbol image, not as text to read; the word above carries the reading.
          mark: { prop: '/close/sub', maxLines: 1, role: 'decorative' }, scale: 1, rotate: 0 });
      }
    }
    if (props.close.url) {
      const t = ease(f, 18, 14);
      if (t > 0) out.texts.push({ kind: 'text', text: props.close.url, x: 475, y: cy + 210 + 20 * (1 - t), align: 'center', size: 46, weight: 500, color: accentHi, font: 'display', spacing: 0.04, mark: { prop: '/close/url', maxLines: 1 }, scale: 1, rotate: 0 });
    }
  }

  // ---- overline and tag (screen-anchored, readable from frame 0)
  if (props.overline) {
    // White, not accentHi: the overline is small, widely tracked text over the backdrop's red glow (top right of the
    // Lotus background). On the real pixels pink measured 5.5:1 at worst (passes the ratio) but read poorly, pink on
    // red being the same hue; white measures 14.9:1. The kit keeps red/pink on black for large titles only.
    out.texts.push({ kind: 'text', text: `— ${props.overline.toUpperCase()}`, x: OVERLINE.x, y: OVERLINE.y, align: 'center', size: OVERLINE.size, weight: 700, color: fg, font: 'display', spacing: 0.2, mark: { prop: '/overline', maxLines: 1 }, scale: 1, rotate: 0 });
  }
  if (props.tag) {
    out.texts.push({ kind: 'text', text: props.tag, x: TAG.x, y: TAG.y, align: 'center', size: TAG.size, weight: 500, color: muted, font: 'body', spacing: 0.02, mark: { prop: '/tag', maxLines: 1, role: 'secondary' }, scale: 1, rotate: 0 });
  }
  return out;
}

/**
 * Where the speech bubble of a party goes: above a side party, to the right of
 * the top one, below the patient; always inside the conservative side margins
 * (70 .. 880).
 */
export function bubbleAnchor(slot: Pt, width: number): Pt {
  let at: Pt;
  if (slot === PATIENT || (slot.x === PATIENT.x && slot.y === PATIENT.y)) at = { x: PATIENT.x, y: LIMBO.y - 70 };
  else if (Math.abs(slot.x - PATIENT.x) < 40) at = { x: slot.x + PARTY_CARD / 2 + 20 + width / 2, y: slot.y };
  // Above the docked ticket (which sits on the card's top edge), so the two never overlap.
  else at = { x: slot.x, y: slot.y - PARTY_CARD / 2 - 72 };
  return { x: clamp(at.x, 70 + width / 2, 880 - width / 2), y: at.y };
}
