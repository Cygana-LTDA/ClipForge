/**
 * Zones of the DataSound frame, in 1080 × 1920 px.
 *
 * `reference` follows docs/index.html#animacao-catalogo (measured on the viral
 * references): pill ~10%, metric title ~18%, dots ~22%, chart 27–77%, x axis
 * ~77%, year ~85%, value ~88%, source 90–95%.
 *
 * KNOWN CONFLICT: in `reference`, year, value and source sit below y = 1580,
 * i.e. inside the 340 px minimum bottom margin of the safe-area lint (6.10,
 * "bloqueia"). `safe` keeps every text above 1580 by compressing the chart to
 * ~24–66%. User decision of 15/12/2026: `safe` is the default from the v2
 * templates on (props.ts SHARED_FIELDS_V2); v1 keeps `reference` as default so
 * saved revisions render unchanged. These zones themselves must not change:
 * both versions draw them.
 */

export type DataSoundLayoutName = 'reference' | 'safe';

export interface DataSoundLayout {
  pillY: number;
  pillHeight: number;
  pillWidth: number;
  titleY: number;
  dotsY: number;
  /** Chart zone (ghost icon is centered in it). */
  chartTop: number;
  chartBottom: number;
  scaleLabelY: number;
  plot: { left: number; right: number; top: number; bottom: number };
  axisLabelY: number;
  yearY: number;
  valueY: number;
  sourceTop: number;
}

/** Plot x range: 80 px from the left, 128 px from the right (the right side keeps clear of the platform buttons). */
const PLOT_X = { left: 80, right: 952 } as const;

export const DATA_SOUND_LAYOUTS: Record<DataSoundLayoutName, DataSoundLayout> = {
  reference: {
    pillY: 192, // 10%
    pillHeight: 84,
    pillWidth: 702, // 65% of 1080
    titleY: 346, // 18%
    dotsY: 422, // 22%
    chartTop: 518, // 27%
    chartBottom: 1478, // 77%
    scaleLabelY: 556,
    plot: { ...PLOT_X, top: 596, bottom: 1444 },
    axisLabelY: 1488, // ~77.5%
    yearY: 1632, // 85%
    valueY: 1692, // 88%
    sourceTop: 1762, // 91.8–94.9% with two lines
  },
  safe: {
    pillY: 192,
    pillHeight: 84,
    pillWidth: 702,
    titleY: 330,
    dotsY: 400,
    chartTop: 462,
    chartBottom: 1262,
    scaleLabelY: 496,
    plot: { ...PLOT_X, top: 534, bottom: 1226 },
    axisLabelY: 1270,
    yearY: 1344,
    valueY: 1410,
    sourceTop: 1494, // two lines end at ~1554 < 1580
  },
};

/**
 * From v4 on: `safe` with every text inside the conservative margins (200 to 1380), so the lint has nothing to say about
 * a metric that is right and its warnings are about the piece.
 */
export const DATA_SOUND_LAYOUTS_V4: Record<DataSoundLayoutName, DataSoundLayout> = {
  ...DATA_SOUND_LAYOUTS,
  safe: {
    pillY: 236,
    pillHeight: 84,
    pillWidth: 702,
    titleY: 340,
    dotsY: 410,
    chartTop: 456,
    chartBottom: 1176,
    scaleLabelY: 490,
    plot: { ...PLOT_X, top: 528, bottom: 1140 },
    axisLabelY: 1184,
    yearY: 1256,
    valueY: 1322,
    sourceTop: 1400,
  },
};

/**
 * The same frame on the horizontal, 1920 × 1080: what is being told on the left, the chart on the right. `safe` ends
 * above the caption area; `reference` is for a piece without captions and takes that room for the chart.
 */
export interface DataSoundWideLayout {
  /** Left edge of the pill and of the column of text. */
  left: number;
  columnWidth: number;
  columnTop: number;
  columnBottom: number;
  pillY: number;
  pillHeight: number;
  pillWidth: number;
  /** The dots stay over the chart, on the line of the pill. */
  dotsY: number;
  scaleLabelY: number;
  plot: { left: number; right: number; top: number; bottom: number };
  axisLabelY: number;
  sourceTop: number;
}

const WIDE = { left: 96, columnWidth: 590, columnTop: 186, pillY: 98, pillHeight: 84, pillWidth: 702, dotsY: 98, scaleLabelY: 206, sourceTop: 930 } as const;
const WIDE_PLOT = { left: 780, right: 1764, top: 250 } as const;

export const DATA_SOUND_WIDE_LAYOUTS: Record<DataSoundLayoutName, DataSoundWideLayout> = {
  safe: { ...WIDE, columnBottom: 690, plot: { ...WIDE_PLOT, bottom: 630 }, axisLabelY: 676 },
  reference: { ...WIDE, columnBottom: 890, plot: { ...WIDE_PLOT, bottom: 820 }, axisLabelY: 866 },
};
