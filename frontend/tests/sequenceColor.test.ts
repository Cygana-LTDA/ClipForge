import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as color from '../src/color/sequenceColor.ts'
import { refusalOf } from '../src/color/sequenceColorWords.ts'
import type { ColorCapabilities, ColorCurveSpec, ColorLayerType, ColorPoint, Grade } from '../src/color/sequenceColor.ts'
import { addPoint, colorCurve, dropPoint, movePoint } from '../src/color/sequenceColorCurve.ts'
import { correctionOf, styleOn, withStyle } from '../src/color/sequenceColorStyles.ts'
import { ColourTables } from '../src/color/colorTables.ts'
import { draftFirst, readTables } from '../src/color/sequenceColorLive.ts'
import { clippedShares, LEVELS, vectorPlace, vectorscope, waveform } from '../src/color/sequenceColorScopes.ts'
import { readFinishing } from '../src/sequence/base/sequenceFinishForm.ts'
import { latestOnly } from '../src/shared/latestOnly.ts'
import type { SequenceDocument, VideoFinish } from '../src/sequence/base/sequenceAssembly.ts'

const spec = (min: number, max: number, standard = 0) => ({ default: standard, min, max, unit: '' })
const type = (part: Partial<ColorLayerType> = {}): ColorLayerType => ({ values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true, ...part })
const capabilities: ColorCapabilities = {
  version: 1, mathVersion: 1, maxLayers: 16, maxLayerName: 60, maxCurvePoints: 16, maxKeys: 32, strength: spec(0, 1, 1), blends: ['normal'], inputs: ['previous', 'base'],
  types: { adjust: type({ values: { exposure: spec(-4, 4) } }), sepia: type(), log: type({ first: true, takesStrength: false }), lut: type() },
}
const grade = (...layers: Grade['layers']): Grade => ({ version: 1, mathVersion: 1, layers })
const exposure = capabilities.types.adjust.values.exposure

// ---- The line of a curve ----

const fixture = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/color-curves.json', import.meta.url), 'utf8')) as
  { curve: string; points: ColorPoint[]; samples: ColorPoint[] }[]
const curves: Record<string, ColorCurveSpec> = {
  master: { minX: 0, maxX: 1, minY: 0, maxY: 1, neutral: null, ends: 'extend', minGap: .04, unitX: '', unitY: '' },
  hueHue: { minX: 0, maxX: 360, minY: -60, maxY: 60, neutral: 0, ends: 'around', minGap: 35, unitX: 'deg', unitY: 'deg' },
  lumaSaturation: { minX: 0, maxX: 1, minY: 0, maxY: 2, neutral: 1, ends: 'hold', minGap: .1, unitX: '', unitY: 'factor' },
}

test('the line on the screen is the curve of the server', () => {
  assert.ok(fixture.length > 0)
  for (const { curve, points, samples } of fixture) {
    const at = colorCurve(points, curves[curve])
    for (const { x, y } of samples) assert.ok(Math.abs(at(x) - y) < 1e-7, `${curve} em ${x}`)
  }
})

test('a point enters with room around it, moves between its neighbours and takes the curve away when nothing is left', () => {
  const tone = addPoint([], { x: .3, y: .5 }, curves.master, 16)!
  assert.deepEqual(tone, { points: [{ x: 0, y: 0 }, { x: .3, y: .5 }, { x: 1, y: 1 }], index: 1 })
  assert.equal(addPoint(tone.points, { x: .32, y: .5 }, curves.master, 16), null)
  assert.equal(addPoint(tone.points, { x: .6, y: .5 }, curves.master, 3), null)
  assert.deepEqual(movePoint(tone.points, 1, { x: 2, y: 2 }, curves.master)[1], { x: .96, y: 1 })
  assert.equal(dropPoint(tone.points, 1, curves.master), null)

  // One point alone would move every hue: the others hold the rest of the circle.
  const hue = addPoint([], { x: 350, y: 20 }, curves.hueHue, 16)!
  assert.deepEqual(hue.points.map(point => point.x), [50, 170, 290, 350])
  assert.equal(hue.points[hue.index].y, 20)
  assert.deepEqual(movePoint(hue.points, 3, { x: 400, y: 0 }, curves.hueHue)[3].x, 359)
  assert.deepEqual(movePoint(hue.points, 0, { x: 0, y: 0 }, curves.hueHue)[0].x, 25)
  assert.equal(addPoint(hue.points, { x: 5, y: 0 }, curves.hueHue, 16), null)
})

// ---- Layers ----

test('the name of a layer is an id the contract accepts, and never repeats', () => {
  assert.equal(color.layerId('Pele do João!', []), 'pele-do-joao')
  assert.equal(color.layerId('Sépia', ['sepia', 'sepia-2']), 'sepia-3')
  assert.equal(color.layerId('…', []), 'camada')
  assert.match(color.layerId('a'.repeat(200), ['a'.repeat(60)]), /^[A-Za-z0-9_-]{1,64}$/)
  assert.equal(color.layerTitle({ id: 'correcao-2', type: 'adjust' }), 'Correção 2')
  assert.equal(color.layerTitle({ id: 'pele-do-joao', type: 'adjust' }), 'Pele do joao')
})

test('the simple controls keep what the person put: neither what the program proposed nor a style takes their place', () => {
  const mine = grade({ id: 'correcao', type: 'adjust', values: { exposure: 1 } }, { id: 'auto', type: 'adjust', values: { exposure: .2 } })
  assert.equal(correctionOf(mine), mine.layers[0])
  // Kept as a style, it is still the one of the person; the style itself, on another segment, is not.
  assert.equal(styleOn(mine, [{ id: 'meu', grade: mine }], capabilities)?.kept, 'meu')
  const other = withStyle(grade(), null, { kept: mine }, 0, capabilities) as Grade
  assert.deepEqual([correctionOf(other), styleOn(other, [{ id: 'meu', grade: mine }], capabilities)?.layers.length, color.layerTitle(other.layers[0])], [undefined, 2, 'Correção'])
})

test('a frame without a picture, at the ends of a segment, has the nearest one', () => {
  const document = { tracks: [{ kind: 'audio', items: [{ segmentId: 'a', start: 0, end: 12 }] }, { kind: 'video', items: [{ segmentId: 'a', start: 1, end: 10 }] }] } as unknown as SequenceDocument
  assert.deepEqual([0, 5, 11].map(frame => color.picturedAt(document, 'a', frame)), [1, 5, 9])
  assert.equal(color.picturedAt(document, 'sem imagem', 3), 3)
})

test('a conversion stays before the other layers', () => {
  const start = grade({ id: 'a', type: 'adjust' })
  const withLog = color.addLayer(start, { id: 'log', type: 'log' }, capabilities)
  assert.deepEqual(withLog.layers.map(layer => layer.id), ['log', 'a'])
  assert.equal(color.moveLayer(withLog, 'a', -1, capabilities), null)
  const two = color.addLayer(withLog, { id: 's', type: 'sepia' }, capabilities)
  assert.deepEqual(color.moveLayer(two, 's', -1, capabilities)!.layers.map(layer => layer.id), ['log', 's', 'a'])
  assert.deepEqual(color.duplicateLayer(two, 'a').layers.map(layer => layer.id), ['log', 'a', 'a-2', 's'])
})

test('the name of the person keeps its accents, and the id stays', () => {
  const sky = color.nameLayer({ id: 'correcao', type: 'adjust' }, '  Céu   mais frio ', 60)
  assert.deepEqual(sky, { id: 'correcao', type: 'adjust', name: 'Céu mais frio' })
  assert.equal(color.layerTitle(sky), 'Céu mais frio')
  // Empty, or what it is called by itself: the document keeps its old bytes.
  for (const text of [' ', 'Correção']) assert.deepEqual(color.nameLayer(sky, text, 60), { id: 'correcao', type: 'adjust' })
  assert.equal(color.nameLayer(sky, 'a'.repeat(80), 60).name!.length, 60)
  const copies = color.duplicateLayer(color.duplicateLayer(grade(sky), 'correcao'), 'correcao').layers
  assert.deepEqual(copies.map(layer => [layer.id, layer.name]), [['correcao', 'Céu mais frio'], ['correcao-3', 'Céu mais frio 3'], ['correcao-2', 'Céu mais frio 2']])
})

const log: Grade['layers'][number] = { id: 'log', type: 'log', options: { profile: 'v-log' } }
const technical: Grade['layers'][number] = { id: 'fabricante', type: 'lut', options: { role: 'technical' } }

test('a conversion takes the place of the one there was, and the rest of the colour stays', () => {
  const start = grade(technical, { id: 'log', type: 'adjust' })
  const converted = color.convertGrade(start, [log], capabilities)
  assert.deepEqual(converted.layers.map(layer => [layer.id, layer.type]), [['log-2', 'log'], ['log', 'adjust']])
  assert.equal(color.hasConversions(converted, [log], capabilities), true)
  assert.equal(color.hasConversions(start, [log], capabilities), false)
  assert.deepEqual(color.addLayer(converted, technical, capabilities).layers.map(layer => layer.id), ['log-2', 'fabricante', 'log'])
})

test('the still conversion is a part of its own, and its table is asked for once', async () => {
  const moving = grade(log, { id: 'a', type: 'adjust', keys: { exposure: [{ frame: 0, value: 1, curve: 'linear' }, { frame: 40, value: 2, curve: 'linear' }] } })
  const parts = color.gradeParts(moving, capabilities)
  assert.deepEqual(parts.map(part => [part.layers.map(layer => layer.id), color.partClock(part, 30)]), [[['log'], 0], [['a'], 30]])
  assert.equal(color.gradeParts(grade(log, technical, { id: 'a', type: 'adjust' }), capabilities).length, 1)
  assert.equal(color.gradeParts(grade({ id: 'a', type: 'adjust' }), capabilities).length, 1)

  const asked: string[] = []
  const table = () => [{ size: 2, values: new Float32Array(24) }]
  const keep = new ColourTables(async text => { asked.push(text); return table() }).keeper(200)
  const { signal } = new AbortController()
  const first = await keep.get('conversão', 0, signal)
  for (const rest of ['a', 'b', 'c']) { await keep.get(rest, 0, signal); assert.equal(await keep.get('conversão', 0, signal), first) }
  assert.deepEqual(asked, ['conversão', 'a', 'b', 'c'])
  // 96 bytes each, with room for two: the ones that nobody used left.
  assert.deepEqual([keep.has('conversão', 0), keep.has('c', 0), keep.has('a', 0)], [true, true, false])
})

test('keys that move nothing are saved as they are, and do not ask for a table at every frame', () => {
  const key = (value: number, frame = 10) => ({ frame, value, curve: 'linear' })
  const lut = { id: 'l', type: 'lut', options: { role: 'creative' } }
  const [one, still, two] = [[key(1)], [key(1), key(1, 20)], [key(1), key(2, 20)]].map(points => grade({ id: 'a', type: 'adjust', keys: { exposure: points } }, lut))
  assert.equal(color.gradeToSave(one), one)
  assert.deepEqual([one, still, two].map(item => color.partClock(item, 30)), [0, 0, 30])
})

test('what the server writes by itself is not a change', () => {
  const mine = grade({ id: 'a', type: 'adjust', values: { exposure: 1 } })
  assert.equal(color.gradeText(grade({ type: 'adjust', id: 'a', enabled: true, strength: 1, values: { exposure: 1 } })), color.gradeText(mine))
  assert.notEqual(color.gradeText(grade({ ...mine.layers[0], enabled: false })), color.gradeText(mine))
  assert.notEqual(color.gradeText(grade({ ...mine.layers[0], name: 'Céu' })), color.gradeText(mine))
  assert.equal(color.gradeText(null), null)
})

test('a style is a copy: it counts from the start of the segment and leaves the conversion of the recording', () => {
  const mine = grade(log, { id: 'a', type: 'adjust', keys: { exposure: [{ frame: 25, value: 1, curve: 'linear' }] } })
  const style = color.styleOf(mine, 20, false, capabilities) as Grade
  assert.deepEqual(style.layers.map(layer => [layer.id, layer.keys?.exposure[0].frame]), [['a', 5]])
  assert.equal((color.styleOf(mine, 20, true, capabilities) as Grade).layers.length, 2)
  assert.match(color.styleOf(mine, 30, false, capabilities) as string, /começa antes/)
  assert.match(color.styleOf(grade(log, { id: 'b', type: 'adjust' }), 0, false, capabilities) as string, /Não há cor para guardar/)

  const there = grade(log, { id: 'a', type: 'sepia' })
  const ids = (result: Grade | string) => (result as Grade).layers.map(layer => layer.id)
  assert.deepEqual(ids(color.applyStyle(there, style, 'add', 0, capabilities)), ['log', 'a', 'a-2'])
  assert.deepEqual(ids(color.applyStyle(there, style, 'replace', 0, capabilities)), ['log', 'a'])
  // One with its own conversion takes the place of the other: two in a row would convert twice.
  assert.deepEqual(ids(color.applyStyle(there, grade(technical), 'add', 0, capabilities)), ['fabricante', 'a'])
  assert.match(color.applyStyle(there, style, 'add', 0, { ...capabilities, maxLayers: 2 }) as string, /seriam 3/)
})

test('a turn of hue keeps the formulas it was made with, and a new one gets the ones of today', () => {
  // Which curves changed, and in which version, is the server's to say: the rule is the same for whatever comes next.
  const today: ColorCapabilities = { ...capabilities, mathVersion: 2, types: { ...capabilities.types, adjust: type({ curves: { ...curves, hueHue: { ...curves.hueHue, mathVersion: 2 } } }) } }
  const later: ColorCapabilities = { ...today, mathVersion: 3, types: { adjust: type({ curves: { ...today.types.adjust.curves, lumaSaturation: { ...curves.lumaSaturation, mathVersion: 3 } } }) } }
  const turn = (y: number, more: object = {}) => ({ id: 'a', type: 'adjust', curves: { hueHue: [{ x: 40, y }] }, ...more })
  const [old, plain] = [grade(turn(20)), grade({ id: 'a', type: 'adjust' })]
  const [saved, bare] = [old.layers[0], plain.layers[0]]
  assert.equal(color.currentMath(saved, turn(30), old, today).mathVersion, undefined)
  assert.deepEqual(color.oldCurves(saved, old, today), ['hueHue'])
  const begun = color.currentMath(bare, turn(30), plain, today)
  assert.equal(begun.mathVersion, 2)
  assert.deepEqual([color.oldCurves(begun, plain, today), color.oldCurves(begun, plain, later)], [[], []])
  assert.equal(color.currentMath(begun, turn(31, { mathVersion: 2 }), plain, today).mathVersion, 2)
  // Reset, the curve leaves nothing behind.
  assert.deepEqual(color.currentMath(begun, { id: 'a', type: 'adjust', mathVersion: 2 }, plain, today), bare)
  const fresh = color.emptyGrade(today)
  assert.equal(color.currentMath(bare, turn(30), fresh, today).mathVersion, undefined)

  const both = { ...begun, curves: { ...begun.curves, lumaSaturation: [{ x: .5, y: 1.5 }], master: [{ x: .5, y: .6 }] } }
  assert.deepEqual([color.oldCurves(both, plain, later), color.oldCurves(both, plain, today)], [['lumaSaturation'], []])
  const only = { id: 'a', type: 'adjust', curves: { lumaSaturation: both.curves.lumaSaturation } }
  assert.deepEqual([color.currentMath(bare, only, plain, later).mathVersion, color.currentMath(bare, only, plain, today).mathVersion], [3, undefined])

  // A saved style enters a new grade with its own formulas, and leaves an old one with its text as it was.
  const enters = (style: Grade, into: Grade) => (color.applyStyle(into, style, 'add', 0, today) as Grade).layers.at(-1)!.mathVersion
  assert.deepEqual([enters(old, fresh), enters(old, plain), enters({ ...fresh, layers: [saved] }, plain), enters(plain, fresh)], [1, undefined, 2, undefined])
  assert.equal(enters({ ...fresh, layers: [turn(20, { mathVersion: 1 })] }, old), undefined)
  assert.notEqual(color.gradeText(old), color.gradeText(grade(turn(20, { mathVersion: 2 }))))
})

test('what is the default is not written, and a layer nobody touched is no colour', () => {
  const layer = { id: 'a', type: 'adjust' }
  const changed = color.setValue(layer, 'exposure', 1.23456, exposure, 0)
  assert.deepEqual(changed.values, { exposure: 1.2346 })
  assert.deepEqual(color.setValue(changed, 'exposure', 0, exposure, 0), layer)
  assert.deepEqual(color.setEnabled(color.setEnabled(layer, false), true), layer)
  assert.equal(color.gradeToSave(grade(layer)), null)
  assert.ok(color.gradeToSave(grade(changed)))
  assert.ok(color.gradeToSave(grade({ id: 's', type: 'sepia' })))
})

test('a control that moves lives in the keys, with one key a frame', () => {
  const still = color.setValue({ id: 'a', type: 'adjust' }, 'exposure', 1, exposure, 0)
  const moving = color.setValue(color.toggleMoving(still, 'exposure', exposure, 10), 'exposure', 3, exposure, 20)
  assert.equal(moving.values, undefined)
  assert.deepEqual(moving.keys!.exposure, [{ frame: 10, value: 1, curve: 'linear' }, { frame: 20, value: 3, curve: 'linear' }])
  assert.equal(color.valueAt(moving, 'exposure', exposure, 15), 2)
  assert.equal(color.valueAt(moving, 'exposure', exposure, 99), 3)
  assert.deepEqual(color.toggleMoving(moving, 'exposure', exposure, 15), { id: 'a', type: 'adjust', values: { exposure: 2 } })
  // The strength has a place of its own in the layer.
  const strength = color.toggleMoving(color.setValue(still, color.STRENGTH, .5, capabilities.strength, 0), color.STRENGTH, capabilities.strength, 0)
  assert.equal(strength.strength, undefined)
  assert.equal(strength.keys!.strength[0].value, .5)
})

test('every step of a control is a round number', () => {
  assert.equal(color.stepOf({ min: -4, max: 4 }), .05)
  assert.equal(color.stepOf({ min: -100, max: 100 }), 1)
  assert.equal(color.stepOf({ min: 0, max: 360 }), 2)
  assert.equal(color.stepOf({ min: -.25, max: .25 }), .002)
})

// ---- Wheels and mesh ----

test('a place on the wheel and its numbers go and come back, and the light of the wheel stays', () => {
  const gain = spec(.25, 2, 1)
  const reach = color.wheelReach(gain)
  for (const place of [{ x: 0, y: 0 }, { x: .5, y: .2 }, { x: -.3, y: -.6 }, { x: 0, y: 1 }]) {
    const numbers = color.wheelNumbers(place, [1.1, 1.1, 1.1], gain, reach)
    assert.ok(Math.abs(numbers.reduce((sum, value) => sum + value, 0) / 3 - 1.1) < 1e-3)
    const back = color.wheelPlace(numbers, reach)
    assert.ok(Math.hypot(back.x - place.x, back.y - place.y) < .02, JSON.stringify([place, back]))
  }
  // Up is red, as in the vectorscope beside it.
  const [red, green, blue] = color.wheelNumbers({ x: 0, y: .8 }, [1, 1, 1], gain, reach)
  assert.ok(red > green && red > blue)
})

test('a point of the mesh takes its neighbours along, less and less, around the circle', () => {
  const specs = { hue: { rows: 5, columns: 12, default: 0, min: -60, max: 60, unit: 'deg' }, saturation: { rows: 5, columns: 12, default: 1, min: .25, max: 2, unit: 'factor' } }
  const flat = { hue: color.meshRows(undefined, 'hue', specs.hue), saturation: color.meshRows(undefined, 'saturation', specs.saturation) }
  const moved = color.moveMesh(flat, { row: 2, column: 0 }, { hue: 30, saturation: 1.5 }, 2, specs)
  assert.equal(moved.hue[2][0], 30)
  assert.equal(moved.hue[2][1], 20)
  assert.equal(moved.hue[2][11], 20)
  assert.equal(moved.hue[2][3], 0)
  assert.equal(moved.saturation[2][0], 1.5)
  assert.equal(color.moveMesh(flat, { row: 2, column: 0 }, { hue: 10, saturation: 1 }, 0, specs).hue[2][1], 0)
  assert.equal(color.setGrids({ id: 'm', type: 'color-warper' }, flat, specs).grids, undefined)
})

// ---- The segment ----

const document = (videoFinish?: { settings: VideoFinish; offset: number }) => ({
  original: undefined, segments: [{ id: 's', startFrame: 100, endFrame: 160 }], assembly: { segments: [{ input: { id: 's' }, video: 'v', videoFinish }] },
}) as unknown as SequenceDocument

test('the colour goes with everything the finishing already had', () => {
  const settings: VideoFinish = { fit: 'fill', background: 'black', blur: 2, keys: { x: [{ frame: 0, value: 5, curve: 'linear' }], brightness: [{ frame: 0, value: .1, curve: 'linear' }] } }
  const colored = grade({ id: 'a', type: 'sepia' })
  const operation = color.colorOperation(document({ settings, offset: 30 }), 's', [], colored)
  assert.equal(operation.preserveClock, true)
  assert.deepEqual(operation.settings, { fit: 'fill', background: 'black', blur: 2, keys: { x: settings.keys!.x }, grade: colored })
  // Taking the colour away leaves the old controls alone.
  assert.deepEqual(color.colorOperation(document({ settings: { ...settings, grade: colored }, offset: 0 }), 's', [], null).settings, settings)
  assert.deepEqual(color.colorOperation(document(), 's', [], colored), { op: 'finish-video', segmentId: 's', settings: { grade: colored } })
})

test('the form of the finishing gives the grade back as it was', () => {
  const data = new FormData()
  for (const [name, value] of Object.entries({ fit: 'fill', blur: '0', left: '0', top: '0', right: '0', bottom: '0', finishKeys: '{}', grade: JSON.stringify(grade({ id: 'a', type: 'sepia' })) })) data.set(name, value)
  const operation = readFinishing('finish-video', 's', data) as { settings: VideoFinish }
  assert.deepEqual(operation.settings.grade, grade({ id: 'a', type: 'sepia' }))
})

test('a cut keeps its framing when it gets its first finishing', () => {
  const layout = { scale: 1.2, positionX: .5, positionY: -.25, cropX: .1, cropY: 0, cropWidth: .8, cropHeight: 1 }
  const vertical = color.cutFinish({ layout, appearance: { background: 'full-screen' } }, { width: 1080, height: 1920 })
  assert.equal(vertical.fit, 'fill')
  assert.equal(vertical.background, 'black')
  assert.ok(Math.abs(vertical.crop!.right - .1) < 1e-9)
  assert.deepEqual([vertical.keys!.x[0].value, vertical.keys!.y[0].value, vertical.keys!.scaleX[0].value], [270, -240, 1.2])
  assert.equal(color.cutFinish({ layout }, { width: 1920, height: 1080 }).fit, undefined)
})

test('a colour that does not fit another segment says why', () => {
  const moving = grade({ id: 'a', type: 'adjust', keys: { exposure: [{ frame: 40, value: 1, curve: 'linear' }, { frame: 110, value: 2, curve: 'linear' }] } })
  assert.equal(color.copyRefusal(document(), 's', [], grade({ id: 'a', type: 'sepia' }), 0), null)
  assert.match(color.copyRefusal(document(), 's', [], moving, 40)!, /curto/)
  assert.match(color.copyRefusal(document(), 's', [], moving, 60)!, /antes/)
  assert.equal(color.copyRefusal(document({ settings: {}, offset: 25 }), 's', [], moving, 60), null)
  assert.equal(color.shiftGrade(moving, -40).layers[0].keys!.exposure[1].frame, 70)
  const short = grade({ id: 'a', type: 'adjust', keys: { exposure: [{ frame: 40, value: 1, curve: 'linear' }] } })
  // A stretched segment begins before zero on its clock, and takes keys from its own beginning on.
  assert.equal(color.copyRefusal(document({ settings: {}, offset: -30 }), 's', [], color.shiftGrade(short, -70), -30), null)
  assert.match(color.copyRefusal(document({ settings: {}, offset: -30 }), 's', [], short, 45)!, /antes/)
  assert.match(color.copyRefusal(document({ settings: { keys: { contrast: [{ frame: 0, value: 1, curve: 'linear' }] } }, offset: 0 }), 's', [], moving, 0)!, /antigos/)
})

test('the colour of a stretched segment is asked for from zero, at the same moment of its keys', () => {
  const at = (frame: number) => grade({ id: 'a', type: 'adjust', keys: { exposure: [{ frame, value: 1, curve: 'linear' }] } })
  assert.deepEqual(color.fromZero({ grade: at(-20), frame: -30, layer: 'a' }), { grade: at(10), frame: 0, layer: 'a' })
  assert.deepEqual(color.fromZero({ grade: at(20), frame: 30 }), { grade: at(20), frame: 30 })
  assert.deepEqual(color.pictureFromZero('frame?frame=9&clock=-30', JSON.stringify(at(-20))), ['frame?frame=9&clock=0', JSON.stringify(at(10))])
  // The sequence counts from its own beginning.
  assert.deepEqual(color.pictureFromZero('frame?frame=9&clock=-30', JSON.stringify({ segment: at(0), sequence: at(5) })), ['frame?frame=9&clock=0', JSON.stringify({ segment: at(30), sequence: at(5) })])
  assert.deepEqual(color.pictureFromZero('frame?frame=9&clock=30', '{"segment":null}'), ['frame?frame=9&clock=30', '{"segment":null}'])
})

test('a segment that stopped being able to receive the colour is not sent', () => {
  const plain = grade({ id: 'a', type: 'sepia' })
  const old = document({ settings: { keys: { contrast: [{ frame: 0, value: 1, curve: 'linear' }] } }, offset: 0 })
  assert.deepEqual(color.copyTargets(document(), ['s'], [], plain, 0), ['s'])
  assert.deepEqual(color.copyTargets(old, ['s'], [], plain, 0), [])
})

test('the conversion of the recording never replaces one that the person chose', () => {
  assert.equal(color.convertRefusal(document(), 's', [], [log], capabilities), null)
  assert.match(color.convertRefusal(document({ settings: { grade: grade(technical) }, offset: 0 }), 's', [], [log], capabilities)!, /outra conversão/)
})

test('the colour of the sequence is the one of the batch, and its picture is the one on top', () => {
  const base = document()
  const whole = grade({ id: 'a', type: 'sepia' })
  assert.equal(color.sequenceGrade(base, []), null)
  assert.equal(color.sequenceGrade(base, [{ op: 'grade-sequence', settings: whole }]), whole)
  assert.equal(color.sequenceGrade({ ...base, assembly: { ...base.assembly!, grade: whole } }, [{ op: 'grade-sequence', settings: null }]), null)

  const track = (segmentId: string, start: number, end: number) => ({ id: 't' + segmentId, kind: 'video', items: [{ id: segmentId, segmentId, start, end }] })
  const stacked = { ...base, tracks: [track('baixo', 0, 100), track('cima', 40, 60)],
    segments: [{ id: 'baixo', startFrame: 0, endFrame: 100 }, { id: 'cima', startFrame: 40, endFrame: 60 }] } as unknown as SequenceDocument
  assert.deepEqual([10, 45, 80, 400].map(at => color.pictureAt(stacked, at)), [
    { segmentId: 'baixo', frame: 10 }, { segmentId: 'cima', frame: 5 }, { segmentId: 'baixo', frame: 80 }, { segmentId: 'baixo', frame: 99 }])
  assert.equal(color.pictureAt({ ...stacked, tracks: [] }, 0), null)
})

// ---- The live preview ----

test('the tables are read by the size the server says, one or several', () => {
  const bytes = new Float32Array(3 * (8 + 27)).map((_, index) => index).buffer
  const [first, second] = readTables('2, 3', bytes)
  assert.deepEqual([first.size, second.size, first.values.length, second.values[0]], [2, 3, 24, 24])
  assert.throws(() => readTables('2', bytes), /diferente/)
  assert.throws(() => readTables('4', bytes), /incompleta/)
  assert.throws(() => readTables(null, bytes), /tamanho/)
})

test('the last request always wins, and the ones in the middle are never sent', async () => {
  const asked: { input: number; signal: AbortSignal; answer: (value: string) => void; fail: (error: Error) => void }[] = []
  const shown: string[] = []
  const failed: string[] = []
  const live = latestOnly<number, string>((input, signal) => new Promise((answer, fail) => { asked.push({ input, signal, answer, fail }) }),
    { done: result => shown.push(result), failed: error => failed.push((error as Error).message) }, 20)
  for (let input = 1; input <= 4; input++) live.ask(input)
  asked[0].answer('um')
  await new Promise(setImmediate)
  assert.deepEqual([asked.map(item => item.input), shown], [[1, 4], ['um']])
  // One that takes too long is cancelled when there is a newer one, and its late answer is not shown.
  live.ask(5)
  await new Promise(resolve => setTimeout(resolve, 40))
  assert.equal(asked[1].signal.aborted, true)
  asked[1].answer('quatro')
  asked[2].fail(new Error('recusado'))
  await new Promise(setImmediate)
  assert.deepEqual([asked[2].input, shown, failed], [5, ['um'], ['recusado']])
  live.ask(6)
  live.cancel()
  asked[3].answer('seis')
  await new Promise(setImmediate)
  assert.deepEqual(shown, ['um'])
})

test('what is slow comes first as a draft, and whole when the hand stops', async () => {
  const asked: { input: number; whole: boolean; signal: AbortSignal; answer: (value: { result: string; draft: boolean }) => void }[] = []
  const shown: string[] = []
  const live = draftFirst<number, string>((input, whole, signal) => new Promise(answer => { asked.push({ input, whole, signal, answer }) }),
    { done: (result, _, { draft }) => shown.push(result + (draft ? '?' : '')), failed: () => {} }, 10)
  const rest = () => new Promise(resolve => setTimeout(resolve, 30))
  live.ask(1)
  live.ask(2)
  asked[0].answer({ result: 'um', draft: true })
  await rest()
  // The second is on its way: nothing whole of the first is asked for, or the old colour would come back over the new one.
  assert.deepEqual(asked.map(item => [item.input, item.whole]), [[1, false], [2, false]])
  asked[1].answer({ result: 'dois', draft: true })
  await rest()
  assert.deepEqual([asked[2].input, asked[2].whole], [2, true])
  // The hand moves again: the whole one is cancelled and does not hold back the next picture.
  live.ask(3)
  assert.deepEqual([asked[2].signal.aborted, asked[3].input, asked[3].whole], [true, 3, false])
  asked[2].answer({ result: 'dois', draft: false })
  asked[3].answer({ result: 'três', draft: false })
  await rest()
  assert.deepEqual([shown, asked.length], [['um?', 'dois?', 'três'], 4])
  live.cancel()
})

test('the scopes count the picture', () => {
  const pixels = new Uint8Array([255, 0, 0, 255, 0, 0, 0, 255, 128, 128, 128, 255, 10, 20, 30, 255])
  const wave = waveform(pixels, 2, 2)
  assert.equal(wave.red[(LEVELS - 1) * 2], 1)
  assert.equal(wave.luma[64 * 2], 1)
  assert.deepEqual(clippedShares(pixels), { lights: .25, shadows: .25 })
  const middle = vectorscope(pixels, 11)
  assert.ok(middle[5 * 11 + 5] >= 2)
  const red = vectorPlace(255, 0, 0)
  assert.ok(red.y > .99 && red.x < 0)
})

test('only a conversion loses what belongs to a style', () => {
  const layer = { id: 'l', type: 'lut', options: { role: 'creative' }, blend: 'multiply', input: 'base', strength: .5, keys: { strength: [{ frame: 0, value: 1, curve: 'linear' as const }] }, mask: { parts: [] } } as unknown as Grade['layers'][number]
  assert.deepEqual(color.asConversion(layer, capabilities), { layer, left: [] })
  const made = color.asConversion({ ...layer, options: { role: 'technical' } }, capabilities)
  assert.deepEqual(made, { layer: { id: 'l', type: 'lut', options: { role: 'technical' } }, left: ['o jeito de juntar', '«Partir da imagem original»', 'a parte escolhida da imagem', 'a força'] })
  assert.deepEqual(color.asConversion(technical, capabilities).left, [])
})

test('a refusal of the server is about a layer by its name, and says what to do in the words of the screen', () => {
  const of = grade({ id: 'a', type: 'sepia', input: 'base' }, { ...technical, name: 'Da câmera' }, { id: 'b', type: 'adjust', name: 'Pele: fim', input: 'base' })
  const refused = (code: string, values?: Record<string, string | number>, layer = 'b') => refusalOf({ message: 'Do servidor.', refusal: { code, layer, values } }, of)
  const two = refused('two-bases', { table: technical.id })
  assert.equal(two.layer?.id, 'b')
  assert.match(two.text, /^«Pele: fim» e um ajuste mais acima .* o arquivo que converte a gravação \(«Da câmera»\) fica entre os dois/)
  assert.match(refused('base-after-mask').text, /«Pele: fim» só pode partir da imagem original no jeito de juntar comum/)
  assert.deepEqual(refused('out-of-range', { control: 'exposure', min: -4, max: 4, unit: 'stops' }), { layer: of.layers[2], text: '«Pele: fim»: «Luz»: use um valor entre -4 e 4.' })
  assert.equal(refused('base-under-halation').halation, true)
  assert.deepEqual(refusalOf({ message: 'A gravação sumiu.' }, of), { text: 'A gravação sumiu.' })
})
