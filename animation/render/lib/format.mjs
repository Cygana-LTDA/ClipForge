// The frame of a composition (docs/index.html#formato-video): 1080 × 1920 or, in a document v2, 1920 × 1080. A copy of
// what the renderer needs from formats/formats.json, because this folder is plain JavaScript and the TypeScript table
// is only loaded by the lint; test/unit/format.test.mjs fails when they differ. The limit of frames is of the document.

export const VERTICAL = Object.freeze({ name: 'vertical', width: 1080, height: 1920 });
export const HORIZONTAL = Object.freeze({ name: 'horizontal', width: 1920, height: 1080 });
export const FORMATS = Object.freeze([VERTICAL, HORIZONTAL]);

const matches = (format, composition) => Number(format.width === composition?.width) + Number(format.height === composition?.height);

// The format with more of the two measures of the composition, the vertical when they tie: same rule as checkSize in
// src/validate/document.ts, to say which measure is wrong.
export function nearestFormat(composition) {
  const accepted = composition?.version === 1 ? [VERTICAL] : FORMATS;
  return accepted.reduce((best, format) => (matches(format, composition) > matches(best, composition) ? format : best), VERTICAL);
}

// null when the composition is in no format its document version accepts. Every caller after validate.mjs has one.
export function formatOf(composition) {
  const format = nearestFormat(composition);
  return matches(format, composition) === 2 ? format : null;
}

// Pixels of a capture of the whole frame at a device scale: 720 × 1280 or 1280 × 720 in the draft.
export function captureSize({ width, height }, deviceScaleFactor) {
  return { outputWidth: Math.round(width * deviceScaleFactor), outputHeight: Math.round(height * deviceScaleFactor) };
}
