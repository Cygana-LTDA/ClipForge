import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as color from '../src/sequenceColor.ts'
import type { ColorCapabilities, ColorCurveSpec, ColorLayerType, ColorPoint, Grade } from '../src/sequenceColor.ts'
import { addPoint, colorCurve, dropPoint, movePoint } from '../src/sequenceColorCurve.ts'
import { latestOnly, readTables } from '../src/sequenceColorLive.ts'
import { clippedShares, LEVELS, vectorPlace, vectorscope, waveform } from '../src/sequenceColorScopes.ts'
import { readFinishing } from '../src/sequenceFinishForm.ts'
import type { SequenceDocument, VideoFinish } from '../src/sequenceAssembly.ts'

const spec = (min: number, max: number, standard = 0) => ({ default: standard, min, max, unit: '' })
const type = (part: Partial<ColorLayerType> = {}): ColorLayerType => ({ values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true, ...part })
const capabilities: ColorCapabilities = {
  version: 1, mathVersion: 1, maxLayers: 16, maxCurvePoints: 16, maxKeys: 32, strength: spec(0, 1, 1), blends: ['normal'], inputs: ['previous', 'base'],
  types: { adjust: type({ values: { exposure: spec(-4, 4) } }), sepia: type(), log: type({ first: true, takesStrength: false }) },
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

test('a conversion stays before the other layers', () => {
  const start = grade({ id: 'a', type: 'adjust' })
  const withLog = color.addLayer(start, { id: 'log', type: 'log' }, capabilities)
  assert.deepEqual(withLog.layers.map(layer => layer.id), ['log', 'a'])
  assert.equal(color.moveLayer(withLog, 'a', -1, capabilities), null)
  const two = color.addLayer(withLog, { id: 's', type: 'sepia' }, capabilities)
  assert.deepEqual(color.moveLayer(two, 's', -1, capabilities)!.layers.map(layer => layer.id), ['log', 's', 'a'])
  assert.deepEqual(color.duplicateLayer(two, 'a').layers.map(layer => layer.id), ['log', 'a', 'a-2', 's'])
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
  assert.deepEqual(color.refusedMeshPoint('a malha dobra na linha 3, coluna 12.'), { row: 2, column: 11 })
  assert.equal(color.refusedMeshPoint('outra coisa'), null)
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
  assert.match(color.copyRefusal(document({ settings: { keys: { contrast: [{ frame: 0, value: 1, curve: 'linear' }] } }, offset: 0 }), 's', [], moving, 0)!, /antigos/)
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
