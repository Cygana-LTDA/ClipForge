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
