import type { ColorCapabilities } from '../../src/color/sequenceColor'

/** What the server of make-believe says that a colour can do. The numbers do not matter; each kind of control is there once. */
const range = (min: number, max: number, standard = 0, unit = '') => ({ default: standard, min, max, unit })
const wheel = (name: string) => Object.fromEntries(['', 'Red', 'Green', 'Blue'].map(channel => [name + channel, range(-.25, .25)]))
const nothing = { values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true }
const place = { x: range(-.5, 1.5, .5, 'fraction'), y: range(-.5, 1.5, .5, 'fraction'), width: range(.005, 3, .4, 'fraction'), height: range(.005, 3, .4, 'fraction'), rotation: range(-180, 180, 0, 'deg'), feather: range(0, 2, .1, 'side') }
const masks = { maxParts: 8, combine: ['add', 'subtract', 'intersect'], strength: range(0, 1, 1, 'factor'), maxKeys: 240, maxMovingFrames: 3600, types: {
  ellipse: { values: place, keys: true, points: null }, polygon: { values: place, keys: true, points: { min: 3, max: 32 } },
  range: { values: { hueStart: range(0, 360, 0, 'deg'), hueEnd: range(0, 360, 360, 'deg'), clean: range(0, 100, 0, 'percent') }, keys: false, points: null }, person: { values: { blur: range(0, .1, 0, 'side') }, keys: false, points: null } } }
export const grade: ColorCapabilities = {
  version: 1, mathVersion: 1, maxLayers: 16, maxLayerName: 60, maxCurvePoints: 16, maxKeys: 32, strength: range(0, 1, 1), halation: { values: { strength: range(0, 100, 35), size: range(.2, 3, .6) } }, grain: { values: { amount: range(0, 100, 25) } }, masks, blends: ['normal', 'multiply'], inputs: ['previous', 'base'],
  types: {
    adjust: { ...nothing, values: { exposure: range(-4, 4), contrast: range(.5, 2, 1), saturation: range(0, 2, 1), temperature: range(-100, 100), tint: range(-100, 100), ...wheel('lift') },
      curves: { master: { minX: 0, maxX: 1, minY: 0, maxY: 1, neutral: null, ends: 'extend', minGap: .04, unitX: '', unitY: '' } } },
    cinematic: { ...nothing, values: { contrast: range(0, 100, 25, 'percent') } },
    sepia: { ...nothing, values: { amount: range(0, 100, 50, 'percent') } },
    'color-warper': { ...nothing, grids: { hue: { rows: 5, columns: 12, ...range(-60, 60, 0, 'deg') }, saturation: { rows: 5, columns: 12, ...range(.25, 2, 1, 'factor') } } },
    log: { ...nothing, values: { exposure: range(-4, 4) }, options: { profile: { choices: ['s-log3', 'v-log'] } }, first: true, takesStrength: false },
    lut: { ...nothing, options: { role: { choices: ['technical', 'creative'] }, table: { choices: null } } },
  },
} as ColorCapabilities
