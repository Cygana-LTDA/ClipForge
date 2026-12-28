/**
 * Own line-icon set for GhostIcon, drawn for ClipForge on a 48 × 48 grid
 * (stroke only, round caps and joins). No third-party icon pack: these are
 * original paths, reviewed in Git like the rest of the package.
 *
 * Changing a shape changes the frames of existing revisions that use it
 * (needs a new element/template version); adding an icon also changes the
 * enum of every entry that lists ICON_NAMES, so it is a new version too.
 */

export type IconShape =
  | { kind: 'path'; d: string }
  | { kind: 'circle'; cx: number; cy: number; r: number }
  | { kind: 'ellipse'; cx: number; cy: number; rx: number; ry: number }
  | { kind: 'rect'; x: number; y: number; width: number; height: number; rx: number };

const p = (d: string): IconShape => ({ kind: 'path', d });
const c = (cx: number, cy: number, r: number): IconShape => ({ kind: 'circle', cx, cy, r });

export const ICONS = {
  person: [c(24, 13, 7), p('M10 43v-5a10 10 0 0 1 10-10h8a10 10 0 0 1 10 10v5')],
  people: [
    c(18, 16, 6),
    p('M5 42v-4a9 9 0 0 1 9-9h8a9 9 0 0 1 9 9v4'),
    c(32, 13, 5.5),
    p('M30.5 25h4a8.5 8.5 0 0 1 8.5 8.5V42'),
  ],
  car: [
    p('M8 32H5v-6a3 3 0 0 1 3-3h3l5-8h16l5 8h3a3 3 0 0 1 3 3v6h-3'),
    p('M18 32h12'),
    p('M11 23h26'),
    p('M24 15v8'),
    c(13.5, 32, 4.5),
    c(34.5, 32, 4.5),
  ],
  plane: [
    p('M24 4c1.8 0 3 1.9 3 4.2V18l15 9v4l-15-4.2V36l5 3.8V43l-8-2.2-8 2.2v-3.2l5-3.8v-9.2L6 31v-4l15-9V8.2C21 5.9 22.2 4 24 4z'),
  ],
  factory: [
    p('M4 43V23l10 6v-6l10 6v-6l10 6V7h8v36z'),
    p('M10 36h4M20 36h4M30 36h4'),
    p('M34 13h8'),
  ],
  tree: [
    p('M24 31c-8.3 0-14-5.4-14-12.5S15.7 5 24 5s14 6.4 14 13.5S32.3 31 24 31z'),
    p('M24 31v12'),
    p('M24 36l-5-4'),
    p('M24 25l5-4'),
    p('M14 43h20'),
  ],
  globe: [
    c(24, 24, 19),
    { kind: 'ellipse', cx: 24, cy: 24, rx: 8, ry: 19 },
    p('M5 24h38'),
    p('M8.5 14h31'),
    p('M8.5 34h31'),
  ],
  coin: [
    c(24, 24, 19),
    c(24, 24, 14),
    p('M24 15v18'),
    p('M28.5 19.5C27.5 18.6 26 18 24 18c-2.5 0-4.5 1.3-4.5 3.1 0 1.9 2 2.6 4.5 3s4.5 1.2 4.5 3.1c0 1.8-2 3.1-4.5 3.1-2 0-3.6-.6-4.6-1.6'),
  ],
  heart: [p('M24 41S6 30.5 6 18.5C6 12.7 10.3 8 15.5 8c3.6 0 6.7 2 8.5 5 1.8-3 4.9-5 8.5-5C37.7 8 42 12.7 42 18.5 42 30.5 24 41 24 41z')],
  house: [p('M5 23L24 7l19 16'), p('M10 19v24h28V19'), p('M20 43V31h8v12'), p('M33 13V7h5v10.2')],
  phone: [{ kind: 'rect', x: 13, y: 4, width: 22, height: 40, rx: 4 }, p('M20 9h8'), c(24, 38, 1.8)],
  lightning: [p('M27 4L10 27h13l-3 17 18-24H25z')],
  drop: [p('M24 5S10 20.5 10 30a14 14 0 0 0 28 0C38 20.5 24 5 24 5z'), p('M17.5 31.5a7 7 0 0 0 5 6')],
  wheat: [
    p('M24 44V14'),
    p('M24 14c-2.2-2.2-2.2-6.6 0-9 2.2 2.4 2.2 6.8 0 9z'),
    p('M24 22c-4.6 0-8-2.8-8-6.6 4.6 0 8 2.8 8 6.6z'),
    p('M24 22c4.6 0 8-2.8 8-6.6-4.6 0-8 2.8-8 6.6z'),
    p('M24 30c-4.6 0-8-2.8-8-6.6 4.6 0 8 2.8 8 6.6z'),
    p('M24 30c4.6 0 8-2.8 8-6.6-4.6 0-8 2.8-8 6.6z'),
    p('M24 38c-4.6 0-8-2.8-8-6.6 4.6 0 8 2.8 8 6.6z'),
    p('M24 38c4.6 0 8-2.8 8-6.6-4.6 0-8 2.8-8 6.6z'),
  ],
  ship: [
    p('M4 29h40l-5.5 10h-29z'),
    p('M11 29v-8h24v8'),
    p('M17 21v-8h6v8'),
    p('M27 21v-5h5v5'),
    p('M4 44c3 0 3-1.6 6.7-1.6S13.7 44 17.3 44s3.4-1.6 6.7-1.6 3.4 1.6 6.7 1.6 3.4-1.6 6.6-1.6S40.4 44 44 44'),
  ],
  skull: [
    p('M24 5C14.6 5 8 11.6 8 20c0 5.3 2.6 9.2 6 11.5V38h20v-6.5c3.4-2.3 6-6.2 6-11.5 0-8.4-6.6-15-16-15z'),
    c(17.5, 21, 3.5),
    c(30.5, 21, 3.5),
    p('M24 26l-2.2 4h4.4z'),
    p('M19 38v5h10v-5M24 38v5'),
  ],
  baby: [
    c(24, 22, 15),
    p('M24 7c-2.6 0-4 1.8-4 3.6S21.8 13 24 12.4'),
    c(18.5, 21, 1.6),
    c(29.5, 21, 1.6),
    p('M19.5 28c2.6 2.5 6.4 2.5 9 0'),
    p('M9 22.5H6.5M41.5 22.5H39'),
  ],
  book: [p('M24 12c-4.4-3.4-10.6-4.4-19-3.4v29c8.4-1 14.6 0 19 3.4 4.4-3.4 10.6-4.4 19-3.4v-29c-8.4-1-14.6 0-19 3.4z'), p('M24 12v29')],
  flame: [p('M24 44c-7.7 0-13-5.3-13-12.5C11 24 18 20 18 12c3 2 5 5 5.5 8.5C26 18 27 13 26 5c8 5 13 14 13 25 0 8-6.3 14-15 14z'), p('M24 44c-3.3 0-5.5-2.3-5.5-5.4 0-3.7 3-5.6 4-9.1 3.9 2.6 7 5.4 7 9.1 0 3.1-2.2 5.4-5.5 5.4z')],
  chart: [p('M6 6v36h36'), p('M12 34l9-11 7 6 12-15'), p('M33 14h7v7')],
} satisfies Record<string, IconShape[]>;

export type IconName = keyof typeof ICONS;

/** Enum values for manifests (sorted, stable). */
export const ICON_NAMES = (Object.keys(ICONS) as IconName[]).slice().sort();

/** Icons added after the first list was published: only the versions that name them know them. */
export const LATER_ICONS = {
  // The baby of ICONS with a straight mouth, for a subject that is not happy.
  'baby-neutral': [...ICONS.baby.slice(0, 4), p('M20.5 29h7'), ICONS.baby[5]],
} satisfies Record<string, IconShape[]>;

export type AnyIconName = IconName | keyof typeof LATER_ICONS;

export const ICON_NAMES_V2 = [...ICON_NAMES, ...(Object.keys(LATER_ICONS) as AnyIconName[])].sort();
