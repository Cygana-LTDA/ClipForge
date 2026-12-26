import assert from 'node:assert/strict'
import { test } from 'node:test'
import { applyStyle, gradeText, shiftGrade, styleOf } from '../src/color/sequenceColor.ts'
import type { ColorCapabilities, ColorLayer, Grade } from '../src/color/sequenceColor.ts'
import { lastOnes, stepsOf } from '../src/color/sequenceColorLive.ts'
import { addPart, changePart, drawn, dropKeys, followed, heldAt, invertMask, isOfOneFrame, isPlaced, keyFrames, maskAsk, movePoint, needsServer, newPart, outlineOf, personBlocks, personTime, placedLayers, regionOf, removePart, setNumbers, sized,
  splitSide, tableGrade, togglePath, turned, withoutPerson } from '../src/color/sequenceColorMask.ts'
import { videoClock } from '../src/sequenceFinishForm.ts'
import type { SequenceDocument, VideoFinish } from '../src/sequenceAssembly.ts'
import type { ColorMask, MaskKind, MaskPart } from '../src/color/sequenceColorMask.ts'

const spec = (min: number, max: number, standard: number, unit = 'fraction') => ({ default: standard, min, max, unit })
const box = { x: spec(-.5, 1.5, .5), y: spec(-.5, 1.5, .5), width: spec(.005, 3, .4), height: spec(.005, 3, .4), rotation: spec(-180, 180, 0, 'deg'), feather: spec(0, 2, .1, 'side') }
const window: MaskKind = { values: box, keys: true, points: null }
const type = { values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true }
const known = { version: 1, mathVersion: 1, maxLayers: 16, types: { adjust: type } } as unknown as ColorCapabilities
const size = { width: 1000, height: 500 }
const layer = (mask?: ColorMask, more: Partial<ColorLayer> = {}): ColorLayer => ({ id: 'a', type: 'adjust', ...more, ...(mask && { mask }) })
const grade = (...layers: ColorLayer[]): Grade => ({ version: 1, mathVersion: 1, layers })
const near = (actual: Record<string, number>, wanted: Record<string, number>) => { for (const [name, value] of Object.entries(wanted)) assert.ok(Math.abs(actual[name] - value) < 1e-6, `${name}: ${actual[name]} e não ${value}`) }

test('a window that moves keeps the segment on the clock of its keys when only the framing changes', () => {
  const settings = { grade: grade(layer({ parts: [{ id: 'j', type: 'ellipse', keys: { x: [{ frame: 40, value: .2, curve: 'linear' }, { frame: 130, value: .6, curve: 'linear' }] } }] })) } as VideoFinish
  assert.deepEqual(videoClock({ settings, offset: 40 }, 60), { extent: 131, colourMoves: true })
  assert.deepEqual(videoClock({ settings: { grade: grade(layer({ parts: [{ id: 'j', type: 'ellipse' }] })) } as VideoFinish, offset: 40 }, 60), { extent: 100, colourMoves: false })
})

test('the parts join in order, the first one begins the mask, and without parts there is no mask', () => {
  const one = addPart(layer(), newPart('ellipse', undefined))
  const two = addPart(one, { ...newPart('range', one.mask), combine: 'intersect' })
  assert.deepEqual(two.mask!.parts.map(({ id, combine }) => [id, combine]), [['janela-redonda', undefined], ['faixa-de-cor', 'intersect']])
  assert.equal(newPart('ellipse', two.mask).id, 'janela-redonda-2')
  // What is left becomes the first, which joins nothing: the server refuses anything else there.
  assert.deepEqual(removePart(two, 'janela-redonda').mask, { parts: [{ id: 'faixa-de-cor', type: 'range' }] })
  assert.deepEqual(removePart(one, 'janela-redonda'), layer())
  assert.deepEqual(invertMask(invertMask(two, true), false), two)
})

test('the same mask has the same text whatever wrote it, and a new window is a change', () => {
  const mine = layer({ parts: [{ id: 'j', type: 'ellipse', values: { y: .2, x: .1 } }] })
  const server = layer({ invert: false, parts: [{ unseen: [], keys: undefined, values: { x: .1, y: .2 }, strength: 1, invert: false, combine: 'add', type: 'ellipse', id: 'j' }] })
  assert.equal(gradeText(grade(mine)), gradeText(grade(server)))
  assert.notEqual(gradeText(grade(mine)), gradeText(grade(layer())))
})

test('a window is drawn, sized and turned where the hand is, also when it is turned', () => {
  near(drawn('ellipse', { x: 700, y: 400 }, { x: 300, y: 100 }, size), { x: .5, y: .5, width: .4, height: .6 })
  const held = heldAt({ id: 'j', type: 'rectangle', values: { rotation: 90, width: .2, height: .1 } }, window, 0, size)
  // A quarter of a turn clockwise: what was the right side is now below.
  near(outlineOf({ id: 'j', type: 'rectangle' }, held)[1] as unknown as Record<string, number>, { x: 525, y: 350 })
  near(sized(held, { x: 525, y: 350 }, size), { width: .2, height: .1 })
  assert.equal(Math.round(turned(held, { x: 900, y: 250 })), 90)
  // The effect is whole where the drag began, on the left, and gone where it ended.
  near(drawn('gradient', { x: 100, y: 250 }, { x: 350, y: 250 }, size), { x: .225, y: .5, rotation: -90, feather: .5 })
})

test('the points of a polygon follow the hand and the turn, and a new one enters the longest side', () => {
  const part = newPart('polygon', undefined)
  const held = heldAt(part, { ...window, points: { min: 3, max: 32 } }, 0, size)
  assert.deepEqual(movePoint(part, 0, held, { x: held.x, y: held.y }).points![0], { x: .5, y: .5 })
  assert.deepEqual(splitSide({ ...part, points: [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: .2 }] }).points![3], { x: .5, y: .1 })
})

test('the movement of a window starts and stops as one thing, and the last key stays', () => {
  const part: MaskPart = { id: 'j', type: 'ellipse', values: { x: .2 } }
  const moving = setNumbers(togglePath(part, window, 10), { x: .6 }, window, 20)
  assert.deepEqual([keyFrames(moving), Object.keys(moving.keys!).sort()], [[10, 20], ['height', 'rotation', 'width', 'x', 'y']])
  assert.equal(moving.keys!.feather, undefined)
  assert.deepEqual(dropKeys(moving, 20).keys!.x.map(({ frame }) => frame), [10])
  assert.deepEqual(dropKeys(dropKeys(moving, 20), 10).keys!.x.length, 1)
  assert.equal(togglePath(moving, window, 20).keys, undefined)
  assert.equal(togglePath(moving, window, 20).values!.x, .6)
})

test('a followed face takes the place of the window, which keeps its edge and how it joins', () => {
  const face: MaskPart = { id: 'rosto', type: 'ellipse', values: { feather: .06 }, keys: { x: [{ frame: 0, value: .4, curve: 'linear' }] }, unseen: [{ startFrame: 5, endFrame: 9, reason: 'person-lost' }] }
  const kept = followed({ id: 'j', type: 'ellipse', combine: 'subtract', strength: .5, values: { x: .1, feather: .3 } }, face)
  assert.deepEqual(kept, { id: 'j', type: 'ellipse', combine: 'subtract', strength: .5, values: { feather: .3 }, keys: face.keys, unseen: face.unseen })
  assert.deepEqual(regionOf({ x: 0, y: 250, halfX: 100, halfY: 100, turn: 0, edge: 0 }, size), { x: 0, y: .3, width: .1, height: .4 })
})

test('the mask is asked for again only when its picture would be another one', () => {
  const place: ColorMask = { parts: [{ id: 'j', type: 'ellipse' }] }
  const key = (colour: Grade, frame = 0, clock = 0) => maskAsk(colour, 'a', frame, clock)!.key
  const before: ColorLayer = { id: 'antes', type: 'adjust', values: { exposure: 1 } }
  // Its own controls, the layer before it and the frame do not move a window that stands still.
  assert.equal(key(grade(layer(place))), key(grade(before, layer(place, { values: { exposure: 2 } })), 7, 7))
  const range: ColorMask = { parts: [{ id: 'f', type: 'range', values: { clean: 10 } }] }
  assert.equal(key(grade(layer(range))), key(grade(layer(range, { values: { exposure: 2 } }))))
  assert.notEqual(key(grade(layer(range))), key(grade(before, layer(range))))
  assert.notEqual(key(grade(layer(range))), key(grade(layer(range)), 1, 1))
  const moving: ColorMask = { parts: [{ id: 'j', type: 'ellipse', keys: { x: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 9, value: 1, curve: 'linear' }] } }] }
  assert.notEqual(key(grade(layer(moving)), 1, 1), key(grade(layer(moving)), 2, 2))
  assert.deepEqual([place, range, moving].map(isOfOneFrame), [false, true, true])
  // What comes after the layer does not reach its mask, and the server would only have more to refuse.
  assert.equal((JSON.parse(maskAsk(grade(layer(place), before), 'a', 0, 0)!.body) as Grade).layers.length, 1)
  assert.equal(maskAsk(grade(before), 'antes', 0, 0), null)
})

test('dragging a window does not ask for the tables again, and a range alone lives inside them', () => {
  const at = (x: number) => grade(layer({ parts: [{ id: 'j', type: 'ellipse', values: { x } }] }))
  assert.deepEqual(tableGrade(at(.1)), tableGrade(at(.9)))
  const colour = grade(layer({ parts: [{ id: 'f', type: 'range', values: { hueStart: 10 } }] }))
  assert.deepEqual([tableGrade(colour), isPlaced(colour.layers[0].mask!), placedLayers(colour), placedLayers(at(1)).length], [colour, false, [], 1])
  assert.match(needsServer({ ...colour, halation: { enabled: true } })!, /servidor/)
  assert.equal(needsServer({ ...at(.1), halation: { enabled: true } }), null)
  assert.equal(withoutPerson(grade(layer({ parts: [{ id: 'p', type: 'person' }] }))).layers[0].enabled, false)
})

test('the tables of an answer become steps, and a mask that is not there leaves its layer out', () => {
  const values = new Float32Array(0)
  const tables = [{ size: 2, values, steps: { base: 1, steps: [{ tables: 1, fromBase: false, strength: 1 }, { tables: 2, fromBase: true, layer: 'a', strength: .5 }] } }, { size: 3, values }, { size: 4, values }]
  const mask = { image: {} as ImageData, width: 1, height: 1 }
  const [first, second] = stepsOf(tables, new Map([['a', mask]])) as { tables: { size: number }[]; keeps: boolean; fromBase: boolean; mask?: object; strength?: number }[]
  assert.deepEqual([first.tables.map(({ size }) => size), first.keeps, second.tables.map(({ size }) => size), second.keeps, second.fromBase, second.mask, second.strength], [[2], false, [3, 4], true, true, mask, .5])
  assert.deepEqual(stepsOf(tables, new Map([['a', null]]))[1], { tables: [], keeps: true })
  assert.equal(stepsOf([tables[1]], new Map()).length, 1)
})

test('the time to cut a person out counts the frames of the recording and the blocks it is read in', () => {
  const stream = { index: 0, kind: 'video', timeBase: { numerator: 1, denominator: 1000 }, sampleRate: null }
  const cuts = (...ranges: [number, number][]) => personBlocks({ source: { streams: [stream] }, tracks: [{ id: 'v', kind: 'video', unit: 'frame',
    items: ranges.map(([from, to], i) => ({ id: `i${i}`, segmentId: 'a', start: 0, end: 1, text: null, source: { streamIndex: 0, startPts: from * 1000, endPts: to * 1000 } })) }] } as unknown as SequenceDocument, 'a')
  // Three seconds over a border are two blocks, and so is what begins right after one: the second before is cut out too.
  assert.deepEqual([cuts([2, 9]), cuts([8, 11]), cuts([10.5, 12]), cuts([0, 10]), cuts([2, 5], [6, 9]), cuts([2, 9], [31, 35])], [1, 2, 1 + 1, 1, 1, 2])
  assert.deepEqual([personTime(1, 30), personTime(1, 60), personTime(3, 30), personTime(2, 60), personTime(1)], ['de 25 a 60 segundos', 'de 1 a 2 minutos', 'de 1 a 3 minutos', 'de 2 a 4 minutos', 'de 1 a 2 minutos'])
})

test('the last masks are kept, and the oldest one goes first', async () => {
  const keep = lastOnes<number>(2)
  let made = 0
  const ask = (key: string) => keep(key, () => Promise.resolve(++made))
  assert.deepEqual([await ask('a'), await ask('b'), await ask('a'), await ask('c'), await ask('a'), await ask('b')], [1, 2, 1, 3, 1, 4])
})

test('the keys of a window go with the clock, and a style leaves behind where the face was not seen', () => {
  const part: MaskPart = { id: 'j', type: 'ellipse', keys: { x: [{ frame: 30, value: 0, curve: 'linear' }, { frame: 40, value: 1, curve: 'linear' }] }, unseen: [{ startFrame: 32, endFrame: 35, reason: 'x' }] }
  const [moved] = shiftGrade(grade(layer({ parts: [part] })), 5).layers[0].mask!.parts
  assert.deepEqual([keyFrames(moved), moved.unseen![0].startFrame], [[35, 45], 37])
  const style = styleOf(grade(layer({ parts: [part] })), 30, false, known) as Grade
  assert.deepEqual([keyFrames(style.layers[0].mask!.parts[0]), style.layers[0].mask!.parts[0].unseen], [[0, 10], undefined])
  assert.deepEqual(keyFrames((applyStyle(grade(), style, 'add', 100, known) as Grade).layers[0].mask!.parts[0]), [100, 110])
  // A window that began to move before the segment cannot be a style, as an animated control cannot.
  assert.match(styleOf(grade(layer({ parts: [part] })), 35, false, known) as string, /antes do trecho/)
  assert.equal(changePart(layer(), 'j', () => part).mask, undefined)
})
