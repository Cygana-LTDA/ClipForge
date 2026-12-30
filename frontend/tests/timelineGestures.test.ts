import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import type { Operation } from '../src/sequence/base/sequenceAssembly.ts'
import { browser, openPage } from './support/browserPage.ts'
import { recordingAt } from './support/recording.ts'

/** Cutting on the timeline itself: with the mouse, the keys, the bar and the menu, each one a version with its name. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
/** `at`: where the video is, in seconds of the recording, which here are the ones of the version. */
async function open({ rest = '', at }: { rest?: string; at?: number } = {}) {
  await page.open(`?n=${++opened}${rest}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
  if (at !== undefined) await video(at)
}
const video = async (seconds: number) => {
  await page.evaluate(recordingAt(seconds))
  await page.settle()
}
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`)
const lane = (index: number, kind = 'video') => `document.querySelectorAll('.timeline-lane[data-kind=${kind}] .timeline-item')[${index}]`
const bar = (id: string) => page.click(`document.querySelector('.timeline-bar [data-tool="${id}"]')`)
/** The pieces that the screen shows, in seconds. */
const shown = () => page.evaluate<number[][]>(`[...document.querySelectorAll('.timeline-lane[data-kind=video] .timeline-item')].map(item => [item.style.left, item.style.width].map(parseFloat))
  .map(([left, width]) => [left, left + width].map(part => Math.round(part * window.saved().durationFrames / 300) / 10)).sort((a, b) => a[0] - b[0])`)
/** The pieces that are saved. */
const saved = () => page.evaluate<number[][]>('window.saved().segments.map(({ startFrame, endFrame }) => [startFrame / 30, endFrame / 30])')
const tenth = (seconds: number) => Math.round(seconds * 10) / 10
const title = () => text('.timeline-bar h3 span')
const done = (name: string) => page.until(`document.querySelector(".timeline-bar h3 span").textContent.endsWith(${JSON.stringify(name)}) && !document.querySelector(".timeline-saving")`)
const asked = () => page.evaluate<{ url: string; operations: Operation[]; name: string }[]>('window.asked')
const note = () => text('.timeline-note')
/** Where a second of the version is, on a lane. */
async function spot(seconds: number, index = 0, kind = 'video') {
  const { y } = await page.middle(lane(index, kind))
  const x = await page.evaluate<number>(`(() => { const box = document.querySelector('.timeline-items').getBoundingClientRect(); return box.left + box.width * ${seconds} * 30 / window.saved().durationFrames })()`)
  return { x, y }
}

test('«Dividir» cuts at the line, at once, by the bar and by Ctrl B', { skip }, async () => {
  await open({ at: 12 })
  await bar('split')
  await done('Dividir · trecho 2')
  assert.deepEqual(await saved(), [[0, 10], [10, 12], [12, 20], [20, 30]])
  await video(25)
  await page.key('b', { ctrl: true })
  await done('Dividir · trecho 4')
  assert.deepEqual(await saved(), [[0, 10], [10, 12], [12, 20], [20, 25], [25, 30]])
  assert.deepEqual((await asked()).map(({ url, name, operations }) => [url, name, operations.length]), [['apply', 'Dividir · trecho 2', 1], ['apply', 'Dividir · trecho 4', 1]])
  // No form was opened, and nothing waits.
  assert.equal(await text('.pending-changes'), '')
})

test('Delete takes away what is chosen, and with nothing chosen says what to do', { skip }, async () => {
  await open()
  await page.key('Delete')
  assert.match(await note(), /Escolha antes/)
  assert.equal((await asked()).length, 0)
  await page.click(lane(1))
  await page.key('Delete')
  await done('Apagar · trecho 2')
  assert.deepEqual(await saved(), [[0, 10], [10, 20]])
  await page.click(lane(0))
  await page.key('Delete', { shift: true })
  await done('Apagar · trecho 1')
  assert.deepEqual(await saved(), [[10, 20]])
})

test('Q and W trim up to the line, and Shift leaves the space', { skip }, async () => {
  await open({ at: 12 })
  await page.key('q')
  await done('Aparar o começo · trecho 2')
  assert.deepEqual(await saved(), [[0, 10], [10, 18], [18, 28]])
  await video(15)
  await page.key('w')
  await done('Aparar o fim · trecho 2')
  assert.deepEqual(await saved(), [[0, 10], [10, 13], [13, 23]])
  // The line is where the next piece begins, ready for the next cut.
  assert.equal(await page.evaluate('Number(document.querySelector(".timeline-ruler input").value)'), 390)
  await video(4)
  await page.key('w', { shift: true })
  await done('Aparar o fim · trecho 1')
  assert.deepEqual(await saved(), [[0, 4], [10, 13], [13, 23]])
})

test('the keys of the timeline are not of a field, a button or a slider that has the focus', { skip }, async () => {
  await open({ at: 12 })
  await page.click(lane(1))
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await page.click('document.querySelector(".desk-shelf [data-tool=split-at]")')
  await page.until('document.querySelector(".sequence-options .time-field input")')
  const focus = (element: string) => page.evaluate(`${element}.focus()`)
  for (const element of ['document.querySelector(".sequence-options .time-field input")', 'document.querySelector(".timeline-scale input")', 'document.querySelector(".options-nearby button")', 'document.querySelector(".desk-rail button")']) {
    await focus(element)
    for (const key of ['Delete', 'q', 'w']) await page.key(key)
    // A slider has no use for a letter with Ctrl: there it cuts (tests/editingDesk.test.ts).
    if (!element.includes('timeline-scale')) await page.key('b', { ctrl: true })
    assert.deepEqual(await asked(), [], element)
  }
  // On the bar and on the ruler they are the ones of the timeline.
  await focus('document.querySelector(".timeline-bar [data-tool=split]")')
  await page.key('b', { ctrl: true })
  await done('Dividir · trecho 2')
  await focus('document.querySelector(".timeline-ruler input")')
  await page.key('Delete')
  await page.until('window.asked.length === 2')
})

test('dragging an edge trims, shows the time and the picture there, and Esc gives it up', { skip }, async () => {
  await open({ at: 0 })
  const [from, to] = [await spot(19.95, 1), await spot(15.95, 1)]
  await page.press(from)
  await page.carry(to)
  assert.match(await text('.timeline-carried output'), /0:16,0 · fica com 6 s/)
  assert.deepEqual((await shown())[1], [10, 16])
  assert.ok(Math.abs(await page.evaluate<number>('document.querySelector(".stage-source video").currentTime') - 479 / 30) < .02)
  await page.key('Escape')
  await page.letGo()
  assert.deepEqual([await text('.timeline-carried'), await saved(), (await asked()).length], ['', [[0, 10], [10, 20], [20, 30]], 0])
  assert.equal(await page.evaluate('document.querySelector(".stage-source video").currentTime'), 0)
  await page.drag([from, to])
  await done('Aparar o fim · trecho 2')
  // A pixel is more than a frame here, so what the mouse does is known to a tenth of a second.
  assert.deepEqual((await saved()).map(piece => piece.map(tenth)), [[0, 10], [10, 16], [16, 26]])
})

test('an edge pulled out brings the recording back, with everything after it moving away', { skip }, async () => {
  await open({ at: 0 })
  await page.press(await spot(19.95, 1))
  await page.carry(await spot(23.95, 1))
  assert.match(await text('.timeline-carried output'), /mais 4 s · fica com 14 s/)
  // What comes after is already where it will be, and the video shows the last picture that comes in.
  assert.deepEqual((await shown()).map(piece => piece.map(Math.round)), [[0, 10], [10, 24], [24, 34]])
  assert.ok(Math.abs(await page.evaluate<number>('document.querySelector(".stage-source video").currentTime') - 23.97) < .1)
  assert.deepEqual(await saved(), [[0, 10], [10, 20], [20, 30]])
  await page.letGo()
  await done('Esticar o fim · trecho 2')
  assert.deepEqual((await saved()).map(piece => piece.map(tenth)), [[0, 10], [10, 24], [24, 34]])
  await page.press(await spot(10.05, 1))
  await page.carry(await spot(7.05, 1))
  assert.match(await text('.timeline-carried output'), /mais 3 s · fica com 17 s/)
  assert.ok(Math.abs(await page.evaluate<number>('document.querySelector(".stage-source video").currentTime') - 7) < .1)
  await page.letGo()
  await done('Esticar o começo · trecho 2')
  assert.deepEqual((await saved()).map(piece => piece.map(tenth)), [[0, 10], [10, 27], [27, 37]])
  assert.deepEqual((await asked()).map(({ operations }) => operations.map(({ op }) => op).join()), ['extend', 'extend'])
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.until('window.saved().durationFrames === 900')
  // Where the recording begins and ends there is nothing more to bring.
  await page.drag([await spot(.05), await spot(-1)])
  assert.match(await note(), /gravação original começa aqui/)
  await page.drag([await spot(29.95, 2), await spot(28, 2)])
  await done('Aparar o fim · trecho 3')
})

test('a piece that reaches what the split forgot is saved, and the screen says what to check', { skip }, async () => {
  await open({ rest: '&forgot=22' })
  await page.drag([await spot(19.95, 1), await spot(23.95, 1)])
  await done('Esticar o fim · trecho 2')
  assert.match(await note(), /antes de dividir, não voltou. Confira a legenda/)
})

test('a piece dropped over another changes the order, with everything settled while it goes', { skip }, async () => {
  await open()
  await page.press(await spot(5))
  await page.carry(await spot(12))
  assert.match(await text('.timeline-carried output'), /antes do trecho 3/)
  assert.deepEqual(await page.evaluate(`[...document.querySelectorAll('.timeline-lane[data-kind=video] .timeline-item')].filter(item => !item.dataset.carried).map(item => parseFloat(item.style.left)).sort((a, b) => a - b).map(Math.round)`), [0, 67])
  await page.letGo()
  await done('Mover · trecho 1')
  assert.deepEqual(await page.evaluate('window.saved().segments.map(({ id }) => id)'), ['b', 'a', 'c'])
  assert.equal((await asked()).length, 1)
  // The carried one is the one that is chosen, and the arrows go on with it.
  assert.equal(await page.evaluate(`document.querySelector('.timeline-item[aria-pressed=true]').dataset.item`), 'a:video')
  await page.key('ArrowRight', { alt: true })
  await page.until('window.saved().segments.map(({ id }) => id).join("") === "bca"')
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.until('window.saved().segments.map(({ id }) => id).join("") === "abc"')
})

test('in a free place the piece stays, and the click after a drag opens nothing', { skip }, async () => {
  await open()
  await page.click(lane(1))
  await page.key('Delete', { shift: true })
  await done('Apagar · trecho 2')
  const opened = await text('.sequence-options h4')
  await page.drag([await spot(25, 1), await spot(20.8, 1)])
  await done('Mover · trecho 2')
  assert.deepEqual((await saved()).map(([start]) => tenth(start)), [0, 15.8])
  assert.equal(await text('.sequence-options h4'), opened)
})

test('titles, images and animations are carried and trimmed by their own operation', { skip }, async () => {
  await open({ rest: '&layers' })
  await page.drag([await spot(3, 0, 'titles'), await spot(8, 0, 'titles')])
  await done('Mover · título «Olha isso»')
  await page.click(lane(0, 'broll'))
  const times = () => page.evaluate<string[]>(`[...document.querySelectorAll('.sequence-broll .time-field input[type=hidden]')].map(field => field.value)`)
  assert.deepEqual(await times(), ['330', '420'])
  await page.drag([await spot(13.95, 0, 'broll'), await spot(12.45, 0, 'broll')])
  await done('Aparar o fim · B-roll «Praia»')
  // The form of the image follows it: saved from there, it does not go back to where it was.
  assert.deepEqual(await times(), await page.evaluate('[window.saved().broll.items[0].startFrame, window.saved().broll.items[0].endFrame].map(String)'))
  await page.drag([await spot(17.5, 0, 'graphics'), await spot(25, 0, 'graphics')])
  await done('Mover · animação')
  assert.deepEqual((await asked()).map(({ operations: [step] }) => step.op), ['put-title', 'put-broll', 'put-graphics'])
  assert.deepEqual(await page.evaluate(`(() => { const { assembly, broll, graphics, segments } = window.saved()
    return [assembly.titles[0], broll.items[0], graphics.items[0], ...segments].map(({ startFrame, endFrame }) => Math.round((endFrame - startFrame) / 3) / 10) })()`), [3, 1.5, 2, 10, 10, 10])
  await page.click(lane(0, 'titles'))
  await page.key('Delete')
  await done('Apagar · título «Olha isso»')
})

test('the music is carried by the middle and trimmed by the edges, and what is heard stays in its place', { skip }, async () => {
  await open({ rest: '&music=20' })
  const music = () => page.evaluate<number[]>('(({ startFrame, endFrame, fromSeconds, gainDb }) => [startFrame / 30, endFrame / 30, fromSeconds, gainDb].map(part => Math.round(part * 10) / 10))(window.saved().assembly.music)')
  const [from, to] = [await spot(20.05, 0, 'music'), await spot(23.05, 0, 'music')]
  await page.press(from)
  await page.carry(to)
  assert.match(await text('.timeline-carried output'), /0:23,0 · fica com 7 s/)
  await page.key('Escape')
  await page.letGo()
  assert.deepEqual([await music(), (await asked()).length], [[20, 30, 0, -10], 0])
  await page.drag([from, to])
  await done('Aparar o começo · música')
  assert.deepEqual(await music(), [23, 30, 3, -10])
  await page.drag([await spot(29.95, 0, 'music'), await spot(26.95, 0, 'music')])
  await done('Aparar o fim · música')
  await page.drag([await spot(25, 0, 'music'), await spot(12, 0, 'music')])
  await done('Mover · música')
  assert.deepEqual(await music(), [10, 14, 3, -10])
  // Back to where the file begins, and not before it.
  await page.drag([await spot(10.05, 0, 'music'), await spot(2, 0, 'music')])
  await done('Esticar o começo · música')
  assert.deepEqual(await music(), [7, 14, 0, -10])
  assert.match(await note(), /arquivo da música começa aqui/)
  // The note is over the lanes, and what is under it is still of the mouse.
  assert.equal(await page.evaluate(`(() => { const box = document.querySelector('.timeline-note').getBoundingClientRect(); return document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2).closest('.timeline-note') === null })()`), true)
})

test('a caption is carried and trimmed inside its piece, and one made of words stops at them and says why', { skip }, async () => {
  await open({ rest: '&captions' })
  const cues = (piece: number) => page.evaluate<[string, number, number][]>(`window.saved().assembly.segments[${piece}].input.captions.map(({ id, startSeconds, endSeconds }) => [id, startSeconds, endSeconds].map(part => typeof part === 'string' ? part : Math.round(part)))`)
  await page.drag([await spot(2.95, 0, 'captions'), await spot(4, 0, 'captions')])
  await done('Esticar o fim · legenda «Primeira legenda»')
  await page.press(await spot(2.5, 0, 'captions'))
  await page.carry(await spot(4.6, 0, 'captions'))
  // Over the next one it does not go, and the one that is not in the hand stays where it is.
  assert.match(await text('.timeline-carried output'), /Outra legenda está neste lugar/)
  assert.equal(await page.evaluate(`document.querySelectorAll('.timeline-lane[data-kind=captions] [data-carried]').length`), 1)
  await page.letGo()
  await done('Mover · legenda «Primeira legenda»')
  assert.deepEqual(await cues(0), [['um', 2, 5], ['dois', 5, 7]])
  await page.press(await spot(15.95, 2, 'captions'))
  await page.carry(await spot(13.2, 2, 'captions'))
  assert.match(await text('.timeline-carried output'), /«isso» termina aqui.*não pode deixar palavra de fora/)
  await page.letGo()
  await done('Aparar o fim · legenda «olha isso»')
  assert.deepEqual(await cues(1), [['fala', 2, 4]])
  await page.press(await spot(13.95, 2, 'captions'))
  await page.carry(await spot(13.2, 2, 'captions'))
  assert.equal(await page.evaluate('document.querySelector(".timeline-carried output").dataset.bad ?? document.querySelector(".timeline-carried").dataset.bad'), 'true')
  await page.letGo()
  assert.match(await note(), /palavra de fora/)
  assert.equal((await asked()).length, 3)
})

/** The animation as it is saved: what it uses, and where it is. */
const animation = () => page.evaluate<number[] | undefined>('(item => item && [item.fromFrame, item.toFrame, item.startFrame])(window.saved().graphics.items[0])')
const drawn = () => page.evaluate<{ startFrame: number; endFrame: number; status: string }[]>('window.drawn')
/** Pulls the end of the animation to a second of the video, and waits until its drawing is asked for. */
async function resize(seconds: number, from = 560 / 30) {
  const before = (await drawn()).length
  await page.drag([await spot(from - .05, 0, 'graphics'), await spot(seconds, 0, 'graphics')])
  await page.until(`window.drawn.length === ${before + 1} && document.querySelector('.timeline-preparing')`)
}

test('an animation in another size is drawn first, and only then the version changes', { skip }, async () => {
  await open({ rest: '&layers' })
  await resize(25)
  // It goes as far as what was saved of it, and the screen says so.
  assert.match(await note(), /animação gravada termina aqui/)
  assert.deepEqual((await drawn()).map(({ startFrame, endFrame }) => [startFrame, endFrame]), [[0, 90]])
  assert.match(await text('.timeline-preparing'), /Esticar o fim · animação.*na fila.*Cancelar/)
  assert.ok(await page.evaluate('Boolean(document.querySelector(".timeline-lane[data-kind=graphics] .timeline-coming"))'))
  // The person goes on working, and nothing of that is lost.
  await page.click(lane(0, 'titles'))
  await page.key('Delete')
  await done('Apagar · título «Olha isso»')
  assert.deepEqual(await animation(), [0, 60, 500])
  await page.press(await spot(5))
  await page.carry(await spot(6))
  await page.evaluate('window.draw({ status: "completed", progress: 100 })')
  await page.settle()
  // Not under a hand that is carrying something.
  assert.deepEqual([await animation(), (await asked()).length], [[0, 60, 500], 1])
  await page.key('Escape')
  await page.letGo()
  await done('Esticar o fim · animação')
  assert.deepEqual([await animation(), await page.evaluate('window.saved().assembly.titles?.length ?? 0'), await text('.timeline-preparing')], [[0, 90, 500], 0, ''])
})

test('a drawing that fails, is given up or comes late leaves the animation as it was, and says why', { skip }, async () => {
  await open({ rest: '&layers' })
  await resize(18)
  await page.click('document.querySelector(".timeline-preparing button")')
  await page.until('window.drawn[0].status === "cancelled"')
  assert.match(await note(), /Cancelado.*do tamanho que estava/)
  await resize(18)
  await page.evaluate('window.draw({ status: "failed", errorMessage: "O disco encheu." })')
  await page.until('!document.querySelector(".timeline-preparing")')
  assert.match(await note(), /A animação falhou: O disco encheu.*do tamanho que estava/)
  await resize(18)
  await page.drag([await spot(17.5, 0, 'graphics'), await spot(25, 0, 'graphics')])
  await done('Mover · animação')
  const [, , start] = (await animation())!
  await page.evaluate('window.draw({ status: "completed", progress: 100 })')
  await page.until('!document.querySelector(".timeline-preparing")')
  assert.match(await note(), /mudou enquanto o tamanho novo/)
  assert.deepEqual([await animation(), (await asked()).length], [[0, 60, start], 1])
  // Another size takes the place of the one that was on its way, and leaving asks before it is lost.
  await resize(start / 30 + 1.5, start / 30 + 2)
  await resize(start / 30 + 1, start / 30 + 2)
  await page.until('window.drawn[3].status === "cancelled"')
  assert.equal(await page.evaluate('document.querySelectorAll(".timeline-preparing").length'), 1)
  // The same size again waits until the server lets go of the one that was given up.
  await page.evaluate('window.holdCancel = true')
  await page.click('document.querySelector(".timeline-preparing button")')
  await page.drag([await spot(start / 30 + 1.95, 0, 'graphics'), await spot(start / 30 + 1, 0, 'graphics')])
  await page.until('document.querySelector(".timeline-preparing")')
  await page.settle()
  assert.equal((await drawn()).length, 5)
  await page.evaluate('window.letGo()')
  await page.until('window.drawn.length === 6')
  // Deleted, it needs no new size.
  await page.key('Delete')
  await page.until('window.drawn[5].status === "cancelled" && !document.querySelector(".timeline-preparing")')
})

test('leaving with an animation on its way waits for it, and stays with the reason when it is not saved', { skip }, async () => {
  const dialog = 'document.querySelector(".leave-question[open]")'
  const strip = () => text('.pending-changes [role=alert]')
  const leave = async () => { await page.evaluate('window.go("/editing/outro?outro")'); await page.until(dialog) }
  const save = () => page.click(`${dialog}.querySelector(".primary")`)
  const stayed = async () => { await page.until(`!${dialog}`); assert.equal(await page.evaluate('location.search.includes("outro")'), false) }
  await open({ rest: '&layers' })
  await resize(18)
  // Something else that is saved does not make it safe to go.
  await page.click(lane(0, 'titles'))
  await page.key('Delete')
  await done('Apagar · título «Olha isso»')
  await leave()
  assert.match(await page.evaluate(`${dialog}.textContent`), /Preparando a animação/)
  await save()
  await page.evaluate('window.draw({ status: "failed", errorMessage: "O disco encheu." })')
  await stayed()
  assert.match(await strip(), /«Aparar o fim · animação» não foi feito.*O disco encheu/)
  await page.click('[...document.querySelectorAll(".pending-changes button")].find(button => button.textContent === "Entendi")')
  // Drawn, but the server does not take it: nobody touched a button.
  await resize(18)
  await leave()
  await page.evaluate('window.refuse = "Não cabe."; window.draw({ status: "completed", progress: 100 })')
  await stayed()
  assert.match(await strip(), /«Aparar o fim · animação» não foi feito.*Não cabe/)
  // Saved, there is nothing to stay for.
  await resize(18)
  await leave()
  await save()
  await page.evaluate('window.draw({ status: "completed", progress: 100 })')
  await page.until('location.search.includes("outro")')
  assert.equal((await animation())![1] < 60, true)
})

test('a key that is held waits for the hand, and going away from the window saves what it did', { skip }, async () => {
  await open({ rest: '&layers' })
  await page.click(lane(0, 'titles'))
  // The waits of the hand go by when the test says so.
  await page.evaluate(`(() => { const [set, clear, all] = [window.setTimeout, window.clearTimeout, new Map()]; let now = 0, last = 1e9
    window.setTimeout = (go, time, ...rest) => time >= 500 ? (all.set(++last, { go, at: now + time }), last) : set.call(window, go, time, ...rest)
    window.clearTimeout = id => { if (!all.delete(id)) clear.call(window, id) }
    window.pass = time => { now += time; for (const [id, { go, at }] of [...all]) if (at <= now) { all.delete(id); go() } } })()`)
  const down = () => page.evaluate('window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", altKey: true, cancelable: true }))')
  const pass = async (time: number) => { await page.evaluate(`window.pass(${time})`); await page.settle(); return (await asked()).length }
  // Windows takes up to a second to repeat a key.
  await down()
  assert.equal(await pass(1000), 0)
  await down()
  assert.equal(await pass(1000), 0)
  assert.equal(await pass(500), 1)
  await down()
  await page.evaluate('window.dispatchEvent(new Event("blur"))')
  await page.until('window.asked.length === 2')
})

test('the arrows held or touched again are one version, that one «Desfazer» takes back', { skip }, async () => {
  await open({ rest: '&layers' })
  await page.click(lane(0, 'titles'))
  const left = () => page.evaluate<number>(`Math.round(parseFloat(${lane(0, 'titles')}.style.left) * 9)`)
  const seen: number[] = []
  for (const shift of [false, false, false, true, true]) { await page.key('ArrowRight', { alt: true, shift }); seen.push(await left()) }
  assert.deepEqual([seen, (await asked()).length], [[63, 66, 69, 99, 129], 0])
  await done('Mover · título «Olha isso»')
  assert.deepEqual((await asked()).map(({ operations }) => operations.map(step => (step as { startFrame: number }).startFrame)), [[129]])
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.until('window.saved().assembly.titles[0].startFrame === 60')
  // Something else right after it comes after it, and what it reaches is said once.
  await page.click(lane(2))
  await page.key('ArrowLeft', { alt: true })
  await page.key('ArrowLeft', { alt: true })
  await page.key('ArrowLeft', { alt: true })
  assert.match(await note(), /já é o primeiro/i)
  await page.key('Delete')
  await done('Apagar · trecho 1')
  assert.deepEqual((await asked()).slice(1).map(({ name }) => name.replace(/^v\d+ · /, '')).slice(-2), ['Mover · trecho 3', 'Apagar · trecho 1'])
  assert.deepEqual(await page.evaluate('window.saved().segments.map(({ id }) => id)'), ['a', 'b'])
})

test('the magnet holds the edge at the words and at the line, until it is turned off', { skip }, async () => {
  const drop = async () => {
    // The words are asked for when somebody comes to the timeline.
    await page.press(await spot(10.05, 1))
    await page.settle()
    await page.settle()
    await page.carry(await spot(12.56, 1))
    const label = await text('.timeline-carried output')
    const held = await page.evaluate('Boolean(document.querySelector(".timeline-carried > i"))')
    await page.key('Escape')
    await page.letGo()
    return [label.split(' ')[0], held]
  }
  await open({ rest: '&words' })
  await page.evaluate('localStorage.removeItem("clipforge.edit-magnet")')
  await drop()
  assert.deepEqual(await drop(), ['0:12,5', true])
  assert.equal(await page.evaluate('document.querySelector(".timeline-bar [data-tool=magnet]").getAttribute("aria-pressed")'), 'true')
  await page.key('n')
  assert.equal(await page.evaluate('document.querySelector(".timeline-bar [data-tool=magnet]").getAttribute("aria-pressed")'), 'false')
  assert.equal((await drop())[1], false)
  await bar('magnet')
})

test('the right button shows the gestures of the item, at most eight, with icon, name and key', { skip }, async () => {
  await open({ rest: '&layers' })
  const menu = async (item: string) => {
    await page.click(item, 'right')
    await page.until('document.querySelector("[role=menu]")')
    return await page.evaluate<string[]>(`[...document.querySelectorAll('[role=menuitem]')].map(item => (item.querySelector('.tool-icon path') ? '' : 'sem ícone ') + item.querySelector('span').textContent + '|' + (item.querySelector('kbd')?.textContent ?? ''))`)
  }
  assert.deepEqual(await menu(lane(1)), ['Dividir|Ctrl B', 'Aparar o começo|Q', 'Aparar o fim|W', 'Levar para antes|Alt ←', 'Levar para depois|Alt →', 'Apagar|Delete', 'Apagar e deixar o espaço|Shift Delete'])
  assert.equal(await page.evaluate('document.activeElement.textContent'), 'DividirCtrl B')
  await page.key('Escape')
  await page.until('!document.querySelector("[role=menu]")')
  for (const kind of ['titles', 'broll', 'graphics']) {
    const names = await menu(lane(0, kind))
    assert.ok(names.length <= 8 && names.at(-1) === 'Apagar|Delete', kind)
    await page.key('Escape')
  }
  await menu(lane(1))
  await page.click('document.querySelector("[data-act=delete-space]")')
  await done('Apagar · trecho 2')
  assert.deepEqual(await saved(), [[0, 10], [20, 30]])
})

test('Esc closes the menu that has nothing to choose, and the keys work again', { skip }, async () => {
  await open({ rest: '&named', at: 12 })
  await page.click(lane(0, 'titles'), 'right')
  await page.until('document.querySelector("[role=menu]")')
  assert.match(await text('[role=menu]'), /Este título dura o trecho inteiro/)
  await page.key('ArrowDown')
  await page.key('Escape')
  await page.until('!document.querySelector("[role=menu]")')
  await page.key('b', { ctrl: true })
  await done('Dividir · trecho 2')
})

test('a cut that leaves the video shorter than the music shortens it too, in one version, by the gesture and by the form', { skip }, async () => {
  const music = () => page.evaluate<number[]>('(({ startFrame, endFrame, fadeOutFrames, gainDb }) => [startFrame, endFrame, fadeOutFrames, gainDb])(window.saved().assembly.music)')
  await open({ rest: '&music=20', at: 29 })
  await page.key('w')
  await done('Aparar o fim · trecho 3')
  assert.deepEqual(await music(), [600, 870, 45, -10])
  await video(20.5)
  await page.key('w')
  await done('Aparar o fim · trecho 3')
  // Its entrance and exit have half a second, and the entrance takes all of it.
  assert.deepEqual([await music(), (await asked()).map(({ operations }) => operations.length)], [[600, 615, 0, -10], [1, 2]])
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.until('window.saved().durationFrames === 870')
  assert.deepEqual(await music(), [600, 870, 45, -10])
  await page.click(lane(2))
  await page.key('Delete')
  await done('Apagar · trecho 3 · a música saiu junto')
  assert.equal(await page.evaluate('window.saved().assembly.music'), undefined)
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.until('window.saved().assembly.music')
  await page.click(lane(2))
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await page.click('document.querySelector(".desk-shelf [data-tool=delete-piece]")')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  assert.match(await text('.pending-changes'), /1 mudança espera.*Apagar trecho · trecho 3 · a música saiu junto/s)
})

test('quick gestures are all on the screen at once and are saved in order', { skip }, async () => {
  await open({ at: 4 })
  await page.evaluate('window.hold = true')
  for (const at of [4, 14, 24]) { await video(at); await page.key('b', { ctrl: true }) }
  assert.equal((await shown()).length, 6)
  assert.equal((await asked()).length, 1)
  await page.evaluate('window.letGo()')
  await done('Dividir · trecho 5')
  assert.deepEqual((await asked()).map(({ name }) => name), ['Dividir · trecho 1', 'Dividir · trecho 3', 'Dividir · trecho 5'])
})

test('while a form waits, the gesture goes to the same list, after it', { skip }, async () => {
  await open({ at: 12 })
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await page.click('document.querySelector(".desk-shelf [data-tool=split-at]")')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  await video(25)
  await page.evaluate('document.activeElement.blur()')
  await page.key('q')
  await page.until('window.asked.length === 2 && document.querySelector(".pending-changes .primary:enabled")')
  assert.match(await text('.pending-changes'), /2 mudanças esperam.*Aparar o começo · trecho 4/s)
  assert.deepEqual((await asked()).map(({ url, operations }) => [url, operations.length]), [['preview', 1], ['preview', 2]])
  assert.match(await title(), /^v2/)
})

test('the same cut made by the gesture and by the form gives the same version', { skip }, async () => {
  const plain = () => page.evaluate<string>('JSON.stringify(window.saved()).replaceAll(/[0-9a-f]{8}-[0-9a-f-]{27}/g, "novo").replaceAll(/[0-9a-f]{32}/g, "novo")')
  await open({ at: 12 })
  await page.key('b', { ctrl: true })
  await done('Dividir · trecho 2')
  const gesture = await plain()
  await open({ at: 12 })
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await page.click('document.querySelector(".desk-shelf [data-tool=split-at]")')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.click('document.querySelector(".pending-changes .primary:enabled")')
  await page.until('document.querySelector(".timeline-bar h3 span").textContent.startsWith("v3")')
  assert.equal(await plain(), gesture)
})
