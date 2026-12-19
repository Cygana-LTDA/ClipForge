/**
 * Zones of the dev-board frame (pure, no React), in 1080 x 1920 px
 * (docs/index.html#animacao-catalogo, template 3: "Lousa dev").
 *
 * - Label: small orange text centered at 14% (y 269). It is `secondary` for the
 *   layout lint: it sits above the conservative top margin (290) by design of
 *   the reference, and `secondary` only has the minimum-margin rule (120).
 * - Title: typed word by word, block center at 20% (y 384), inside the 17-23%
 *   band for one line; its top stays below the conservative margin (290).
 * - Canvas: 25-80% of the height (y 480 to 1536), x 70 to 950. The right edge
 *   is the minimum margin of 130 px (1080 - 130 = 950) and the left is 70,
 *   above the 48 px minimum. Steps use coordinates RELATIVE to the canvas
 *   (0, 0 = its top-left corner), so a step cannot start outside the safe
 *   area. Text below y 1240 gets the conservative-area warning (not an error).
 */

export const LABEL_Y = 269;
export const TITLE_Y = 384;
export const TITLE_WIDTH = 880;

export const CANVAS = { left: 70, top: 480, width: 880, height: 1056 } as const;

/** Canvas-relative to frame coordinates. */
export const toFrameX = (x: number): number => CANVAS.left + x;
export const toFrameY = (y: number): number => CANVAS.top + y;

/** Frames a step takes to fade out when it is removed (`until` / `untilWord`). */
export const STEP_FADE_FRAMES = 8;

/** Frames the pencil rests after finishing a stroke, and takes to fade out. */
export const PEN_HOLD_FRAMES = 6;
export const PEN_FADE_FRAMES = 6;
export const PEN_SIZE = 120;
