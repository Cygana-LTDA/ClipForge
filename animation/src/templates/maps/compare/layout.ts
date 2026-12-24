/**
 * Zones and timing of maps.compare (pure), in 1080 × 1920 px and frames.
 *
 * - Header: flag equation centered at y 186 (~10%; the references put it at
 *   ~8%, but at 154 the 88 px glyph boxes cross the minimum safe top of 120,
 *   a blocking lint error). It stays above the conservative top (290), so the
 *   layout lint warns about it on purpose.
 * - Subtitle: one line at ~14–16%.
 * - Map of A: 400–1380 (21–72%), azimuthal equal-area on A's mainland.
 * - Source line: top 1440 (75%), like the other templates.
 * - Each comparison: header steps 4 frames apart, A's territory fades in
 *   during 12 frames, the swarm starts at frame 14 and is full 24 frames
 *   (0.8 s) before the comparison ends.
 */
export const COMPARE_LAYOUT = {
  headerY: 186,
  flagWidth: 132,
  flagHeight: 99,
  headerGap: 26,
  equationSize: 88,
  multiplierWidth: 220,
  subtitleTop: 272,
  subtitleSize: 38,
  map: { left: 60, top: 400, right: 1020, bottom: 1380 },
  outlineWidth: 4,
  footnoteTop: 1440,
  footnoteSize: 26,
  headerStagger: 4,
  headerFrames: 10,
  regionFrames: 12,
  swarmStart: 14,
  endHold: 24,
} as const;

/**
 * Horizontal (1920 × 1080): the equation in a column on the left, the map of A
 * on the right with the whole height above the caption band, the source line
 * below the band. The timing is the one of the vertical.
 *
 * - Column: 680 px from x 96, centered on the middle of the map (y 380): the
 *   two flags with "=", then "× N", then the subtitle in up to two lines.
 * - Map: 984 × 648. A tall country uses the height, a wide one the width.
 */
export const COMPARE_LAYOUT_HORIZONTAL = {
  ...COMPARE_LAYOUT,
  column: { left: 96, width: 680, middle: 380 },
  rowGap: 40,
  flagWidth: 216,
  flagHeight: 162,
  headerGap: 36,
  equationSize: 120,
  multiplierSize: 180,
  subtitleSize: 52,
  map: { left: 840, top: 56, right: 1824, bottom: 704 },
  footnoteTop: 924,
  footnoteSize: 40,
} as const;
