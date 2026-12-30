import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'
import { recordingAt } from './support/recording.ts'

/** A version that arrives, because a gesture was saved, takes nothing that the person has open or wrote somewhere else. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
/** `at`: where the line of the timeline is, in seconds. */
async function open(rest: string, at: number) {
  await page.open(`?n=${++opened}${rest}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
  // The rest of the hand before the arrows are saved has its own test (timelineGestures.test.ts): here it only has to end.
  await page.evaluate('void (window.setTimeout = (set => (act, delay = 0, ...rest) => set(act, delay >= 500 && delay <= 1500 ? 20 : delay, ...rest))(window.setTimeout.bind(window)))')
  await page.evaluate(recordingAt(at))
  await page.settle()
}
const lane = (index: number, kind = 'video') => `document.querySelectorAll('.timeline-lane[data-kind=${kind}] .timeline-item')[${index}]`
const button = (words: string, inside = 'body') => `[...document.querySelectorAll(${JSON.stringify(`${inside} button`)})].find(item => item.textContent.trim() === ${JSON.stringify(words)} && item.checkVisibility())`
const field = (label: string) => `[...document.querySelectorAll('label')].find(item => item.textContent.startsWith(${JSON.stringify(label)}) && item.checkVisibility())?.querySelector('input, textarea')`
const value = (label: string) => page.evaluate<string>(`${field(label)}.value`)
/** Writes over what a field has. */
async function write(label: string, words: string) {
  await page.until(field(label))
  await page.evaluate(`(() => { const input = ${field(label)}; input.focus(); input.select() })()`)
  await page.type(words)
}
/** A gesture of the keyboard, with the focus out of the field that was being used, until it is saved. */
async function gesture(key: string, how: { ctrl?: boolean; alt?: boolean } = {}) {
  const before = await page.evaluate<number>('window.asked.length')
  await page.evaluate('document.activeElement.blur()')
  await page.key(key, how)
  await page.until(`window.asked.length > ${before} && !document.querySelector(".timeline-saving")`)
}
const alerts = () => page.evaluate<string>('[...document.querySelectorAll("[role=alert]")].filter(item => item.checkVisibility()).map(item => item.textContent).join(" ")')

const light = '[...document.querySelectorAll(".color-simple label")].find(item => item.textContent.startsWith("Luz")).control'

test('what was opened and changed in the colour stays when a gesture finishes being saved, and is saved after it', { skip }, async () => {
  await open('&colour', 25)
  await page.click(lane(0))
  await page.evaluate(recordingAt(25))
  await page.evaluate('window.hold = true')
  await page.key('b', { ctrl: true })
  await page.evaluate('location.hash = "editing-color"')
  await page.click(button('Mais controles'))
  await page.evaluate(`void (${light}.mark = 1, ${light}.focus())`)
  await page.key('ArrowUp')
  const now = await page.evaluate<string>(`${light}.value`)
  assert.notEqual(now, '0')
  await page.evaluate('window.letGo()')
  await page.until('window.saved().segments.length === 4 && window.saved().assembly.segments.some(({ videoFinish }) => videoFinish?.settings.grade)')
  await page.settle()
  assert.deepEqual(await page.evaluate(`[${light}.mark, ${light}.value, Boolean(document.querySelector('.color-groups'))]`), [1, now, true])
})

test('the second half of a cut that is still being saved has the colour of its piece until it exists', { skip }, async () => {
  await open('&colour', 25)
  await page.evaluate('window.hold = true')
  await page.key('b', { ctrl: true })
  await page.evaluate('location.hash = "editing-color"')
  const piece = 'document.querySelector(".color-adjust h3")?.textContent ?? ""'
  await page.until(`${piece}.startsWith('Trecho 3')`)
  await page.settle()
  assert.match(await page.evaluate(piece), /^Trecho 3/)
  await page.evaluate('window.letGo()')
  await page.until(`${piece}.startsWith('Trecho 4')`)
})

test('the colour goes to another segment when its own does not exist any more', { skip }, async () => {
  await open('&colour', 25)
  await page.click(lane(2))
  await page.evaluate('location.hash = "editing-color"')
  await page.until('document.querySelector(".color-adjust h3")?.textContent.startsWith("Trecho 3")')
  await page.evaluate('document.activeElement.blur()')
  await page.key('Delete')
  await page.until('window.saved().segments.length === 2 && !document.querySelector(".timeline-saving")')
  await page.until('/^Trecho [12] /.test(document.querySelector(".color-adjust h3").textContent)')
  await page.evaluate(`${light}.focus()`)
  await page.key('ArrowUp')
  await page.until('window.saved().assembly.segments.some(({ videoFinish }) => videoFinish?.settings.grade)')
  assert.equal(await page.evaluate('document.querySelector(".color-adjust [role=alert]")'), null)
})

test('the name of another version and what was filled in to check this one stay when a cut is saved', { skip }, async () => {
  await open('', 25)
  await page.evaluate('location.hash = "editing-review"')
  await page.click('document.querySelector("[data-tool=review-board], [data-tool=board]")')
  await write('Quantas imagens', '9')
  await page.evaluate('location.hash = "editing-sequence"')
  await page.settle()
  await page.click(button('Versões', '.desk-rail'))
  await page.click('document.querySelector(".desk-shelf [data-tool=new-version]")')
  await write('Nome da versão', 'Outra')
  await gesture('b', { ctrl: true })
  assert.equal(await value('Nome da versão'), 'Outra')
  await page.evaluate('location.hash = "editing-review"')
  await page.settle()
  assert.equal(await value('Quantas imagens'), '9')
})

test('what was written about the music stays, and the rest follows the version', { skip }, async () => {
  await open('&music', 25)
  await page.click(button('Som', '.desk-rail'))
  await page.click('document.querySelector(".desk-shelf [data-tool=music]")')
  await write('Volume da música', '-20')
  assert.equal(await value('Termina no vídeo em'), '30')
  await gesture('w')
  assert.equal(await page.evaluate('window.saved().durationFrames'), 750)
  assert.deepEqual([await value('Volume da música'), await value('Termina no vídeo em')], ['-20', '25'])
  // The answer about the volume arrives in the middle of another number.
  await page.evaluate('window.hold = true')
  await write('Volume da música', '-12')
  await write('Entrada suave', '2')
  await page.evaluate('window.letGo()')
  await page.until('window.saved().assembly.music.gainDb === -12 && !document.querySelector(".timeline-saving")')
  await page.write('.5')
  await page.key('Tab')
  await page.until('window.saved().assembly.music.fadeInFrames === 75 && !document.querySelector(".timeline-saving")')
  await gesture('z', { ctrl: true })
  assert.deepEqual([await value('Volume da música'), await value('Entrada suave')], ['-12', '0.5'])
})

test('a field of an image or an animation follows it until somebody writes there, and of one that is gone it says so', { skip }, async () => {
  await open('&layers', 12)
  await page.click(lane(0, 'broll'))
  await page.click(button('B-roll', '.desk-rail'))
  await page.evaluate('window.hold = true')
  await page.key('ArrowRight', { alt: true })
  await write('Some em', '14.5')
  assert.equal(await value('Aparece em'), '11.1')
  await page.evaluate('window.letGo()')
  await page.until('window.asked.some(({ url }) => url === "apply") && !document.querySelector(".timeline-saving")')
  // Still being written: the version that arrived did not touch it, and leaving the field saves it.
  assert.deepEqual([await value('Aparece em'), await value('Some em')], ['11.1', '14.5'])
  await page.evaluate('document.activeElement.blur()')
  await page.until('window.saved().broll.items[0].endFrame === 435 && !document.querySelector(".timeline-saving")')
  // What was saved is of the image, and goes with it.
  await gesture('ArrowRight', { alt: true })
  assert.deepEqual([await value('Aparece em'), await value('Some em')], ['11.2', '14.6'])
  await gesture('Delete')
  assert.match(await alerts(), /imagem que você estava mudando saiu da montagem/)
  assert.equal(await value('Some em'), '14.6')

  await page.click(lane(0, 'graphics'))
  await page.click(button('Gráficos', '.desk-rail'))
  await write('Opacidade', '70')
  await gesture('ArrowRight', { alt: true })
  assert.equal(await value('Opacidade'), '70')
  await gesture('Delete')
  assert.match(await alerts(), /animação que você estava mudando saiu da montagem/)
  assert.equal(await value('Opacidade'), '70')
})

test('the package for the AI is made again of the version that arrives, with the times that were written', { skip }, async () => {
  await open('', 25)
  await page.evaluate('location.hash = "sequence-review-context"')
  const pack = () => page.evaluate<string>('document.querySelector(".sequence-context").textContent')
  await page.until('document.querySelector(".sequence-context")?.textContent.includes("v2 · fonte.mp4")')
  await write('até (segundos)', '7')
  await page.evaluate('location.hash = "editing-sequence"')
  await page.settle()
  await page.evaluate('window.holdPack = true')
  await gesture('b', { ctrl: true })
  // The answer of the new version is still on its way: what is there is not about the one before.
  assert.doesNotMatch(await pack(), /v2 · fonte/)
  await page.evaluate('window.letGo()')
  await page.until('document.querySelector(".sequence-context").textContent.includes("v3 · fonte.mp4")')
  assert.equal(await page.evaluate('[...document.querySelectorAll(".sequence-context label")].find(item => item.textContent.startsWith("até")).querySelector("input").value'), '7')
})

test('the options of an item that was taken away say that what was written left with it', { skip }, async () => {
  await open('&layers', 12)
  const words = '.sequence-options form :is(input:not([type=hidden]):not([type=checkbox]), textarea)'
  const typeIn = async () => {
    await page.until(`document.querySelector(${JSON.stringify(words)})`)
    await page.evaluate(`document.querySelector(${JSON.stringify(words)}).focus()`)
    await page.type('1')
  }
  // The words of a title are saved when the field is left: they are in the version before, for «Desfazer», and nothing was lost.
  await page.click(lane(0, 'titles'))
  await typeIn()
  await gesture('Delete')
  await page.until('window.saved().assembly.titles === undefined')
  assert.deepEqual(await page.evaluate('window.asked.filter(({ url }) => url === "apply").map(({ operations }) => operations[0].op)'), ['put-title', 'delete-title'])
  assert.doesNotMatch(await alerts(), /saiu da montagem/)
  // An exact time waits for its button, so what was written there does leave.
  await page.click(lane(1))
  await page.click(button('Trechos', '.desk-rail'))
  await page.click('document.querySelector(\'.desk-shelf [data-tool="trim"]\')')
  await typeIn()
  await gesture('Delete')
  await page.until('window.saved().segments.length === 2')
  assert.match(await alerts(), /O item que você estava mudando saiu da montagem/)
})
