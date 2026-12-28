/** Pure timing and sizing helpers of the story.* scene structures (no React). */

import { Easing } from '../../time/easing.ts';
import { interpolate } from '../../time/interpolate.ts';

/** Frames the hook takes to give way to the reveal. */
export const REVEAL_SWAP_FRAMES = 6;

export interface RevealState {
  hookOpacity: number;
  hookScale: number;
  revealOpacity: number;
  revealScale: number;
}

/**
 * Gancho → Revelação: the hook is on from frame 0 and, from `revealAt`, grows
 * 12% while it fades out; the reveal then pops in from 70% over the same span.
 * Before `revealAt` the reveal is invisible (opacity 0), after it the hook is.
 */
export function revealState(frame: number, revealAt: number): RevealState {
  const t = frame - revealAt;
  return {
    hookOpacity: interpolate(t, [0, REVEAL_SWAP_FRAMES], [1, 0]),
    hookScale: interpolate(t, [0, REVEAL_SWAP_FRAMES], [1, 1.12], { easing: Easing.out(Easing.cubic) }),
    revealOpacity: interpolate(t, [0, REVEAL_SWAP_FRAMES], [0, 1]),
    revealScale: interpolate(t, [0, REVEAL_SWAP_FRAMES + 2], [0.7, 1], { easing: Easing.out(Easing.back(2)) }),
  };
}

/** Width of the story text boxes: symmetric 200 px insets, the conservative side margin (docs/index.html#animacao-lint). */
export const STORY_TEXT_WIDTH = 680;
export const STORY_TEXT_INSET = 200;

/**
 * Big-statement font size from the text (decided from props, no measurement): short claims fill the frame, long
 * ones shrink, and the longest word must fit one line of STORY_TEXT_WIDTH (an uppercase-heavy Exo 2 Black glyph is
 * ~0.72 em, overestimated on purpose), because a word cannot wrap.
 */
export function statementSize(text: string): number {
  const length = [...text].length;
  // Tiers keep 3 lines of the 680 px box enough for the manifest limits (~13 characters per line at 88 px, 16 at 72 px).
  const base = length <= 14 ? 132 : length <= 24 ? 108 : length <= 36 ? 88 : 72;
  const longest = Math.max(1, ...text.split(/\s+/).map((word) => [...word].length));
  return Math.max(56, Math.min(base, Math.floor(STORY_TEXT_WIDTH / (longest * 0.72))));
}

/** Slam of the FALSO/VERDADE stamp: 2.4× → 1× over 6 frames (ease-out) while it fades in over 3. */
export function stampState(frame: number, stampAt: number): { opacity: number; scale: number } {
  const t = frame - stampAt;
  return {
    opacity: interpolate(t, [0, 3], [0, 1]),
    scale: interpolate(t, [0, 6], [2.4, 1], { easing: Easing.out(Easing.cubic) }),
  };
}

/** Default stamp text by verdict. */
export function stampLabel(verdict: 'myth' | 'truth', override: string | undefined): string {
  return override ?? (verdict === 'myth' ? 'FALSO' : 'VERDADE');
}

export interface FactSlot {
  from: number;
  durationInFrames: number;
}

/**
 * Split of a rapid-facts scene among its facts: fact k lasts
 * [floor(k·D/n), floor((k+1)·D/n)). With the perItem rule (n × 120 … n × 240)
 * every slot has 120–240 frames (4–8 s); the references use a block every 5–7 s.
 */
export function factSlots(durationFrames: number, count: number): FactSlot[] {
  return Array.from({ length: count }, (_, k) => {
    const from = Math.floor((k * durationFrames) / count);
    const to = Math.floor(((k + 1) * durationFrames) / count);
    return { from, durationInFrames: to - from };
  });
}

/** Entrance of a text block: rises 40 px and fades in over `frames`, after `delay` frames. */
export function riseIn(frame: number, delay: number, frames = 8): { opacity: number; dy: number } {
  return {
    opacity: interpolate(frame, [delay, delay + frames], [0, 1]),
    dy: interpolate(frame, [delay, delay + frames], [40, 0], { easing: Easing.out(Easing.cubic) }),
  };
}

/** Middle of each part of Mito × Verdade, px. */
export interface MythRows {
  chip: number;
  claim: number;
  stamp: number;
  explanation: number;
}

/** Of the versions before v4, and of a scene without a caption. */
export const MYTH_ROWS: MythRows = { chip: 400, claim: 720, stamp: 1100, explanation: 1360 };

/**
 * The rows above a caption at `captionY`: three lines of explanation end before two lines of caption start. Above
 * 1250 the caption is no longer under the scene, and the rows stay where that height leaves them.
 */
export function mythRowsAbove(captionY: number): MythRows {
  const explanation = Math.min(1110, Math.max(1250, captionY) - 270);
  return { chip: Math.max(250, explanation - 780), claim: explanation - 530, stamp: explanation - 240, explanation };
}
