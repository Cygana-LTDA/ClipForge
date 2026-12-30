import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'
import { recordingAt } from './support/recording.ts'

/** What is saved without a step in between: the screen goes on as it was, and what did not get to the server is not lost. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
async function open(rest = '') {
  await page.open(`?n=${++opened}${rest}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
}
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`)
const press = (name: string, inside = '') => page.click(`[...document.querySelectorAll(${JSON.stringify(`${inside} button`)})].find(button => button.textContent === ${JSON.stringify(name)})`)
const undo = () => page.click('document.querySelector(".desk-actions [data-tool=undo]")')
const pieces = () => page.evaluate<number>('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item").length')
const saved = (name: string) => page.until(`document.querySelector(".timeline-bar h3 span").textContent === ${JSON.stringify(name)} && !document.querySelector(".timeline-saving")`)
const unload = () => page.evaluate<boolean>('window.dispatchEvent(new Event("beforeunload", { cancelable: true }))')
const dialog = '.leave-question[open]'

test('saving keeps the scroll, the enlarging, the place of the video and what is typed, and the address goes to the new version', { skip }, async () => {
  await open('&sequenceRevision=r2')
  const steps = await page.evaluate<number>('history.length')
  const state = () => page.evaluate(`({ scale: document.querySelector('.timeline-scale input').value, left: document.querySelector('.timeline-scroll').scrollLeft, video: document.querySelector('.stage-source video').currentTime,
    typed: document.querySelector('.sequence-options .time-field input').value, same: document.querySelector('.timeline-scroll').mark === 1, steps: history.length })`)
  await press('Trechos', '.desk-rail')
  await page.click('document.querySelector(".desk-shelf [data-tool=split-at]")')
  await page.until('document.querySelector(".sequence-options .time-field input")')
  await page.evaluate(recordingAt(7))
  await page.evaluate(`(() => {
    const type = (input, value) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value); input.dispatchEvent(new Event('input', { bubbles: true })) }
    type(document.querySelector('.timeline-scale input'), '6'); type(document.querySelector('.sequence-options .time-field input'), '3')
    const scroll = document.querySelector('.timeline-scroll'); scroll.mark = 1; requestAnimationFrame(() => { scroll.scrollLeft = 400 })
  })()`)
  await page.settle()
  const before = await state()
  assert.deepEqual(before, { scale: '6', left: 400, video: 7, typed: '3', same: true, steps })
  await undo()
  await saved('v3 · Primeira')
  assert.deepEqual(await state(), before)
  assert.equal(await pieces(), 1)
  assert.equal(await page.evaluate('new URLSearchParams(location.search).get("sequenceRevision")'), 'r3')
  assert.equal(await text('.pending-changes'), '')
})

test('what the server refuses goes back, and says why, and the timeline does not wait for the answer', { skip }, async () => {
  await open()
  await page.evaluate('window.refuse = "Não dá para desfazer agora."')
  await undo()
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  assert.match(await text('.pending-changes [role=alert]'), /«Desfazer» não foi feito\. A linha do tempo voltou ao que está gravado\. Não dá para desfazer agora\./)
  assert.equal(await pieces(), 3)
  assert.equal(await unload(), true)
  // The version before was read when there was nothing else to do.
  await page.until('document.querySelector(".desk-actions [data-tool=undo]:enabled")')
  await page.evaluate('window.hold = true')
  await undo()
  assert.equal(await pieces(), 1)
  assert.match(await text('.timeline-bar h3'), /v3 · Primeira/)
  assert.equal(await unload(), false)
  await page.evaluate('window.letGo()')
  await saved('v3 · Primeira')
  assert.equal(await unload(), true)
})

test('what did not reach the server waits for «Tentar de novo», and leaving asks', { skip }, async () => {
  await open()
  await page.evaluate('window.drop = true')
  await undo()
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  assert.match(await text('.pending-changes'), /O ClipForge não respondeu\. O que você fez continua aqui, sem gravar\.Tentar de novo/)
  assert.match(await text('.timeline-bar h3'), /Sem gravar/)
  assert.deepEqual([await pieces(), await unload()], [1, false])
  await page.evaluate('window.go("/editing/outro?outro")')
  await page.until(`document.querySelector("${dialog}")`)
  assert.equal(await page.evaluate(`[...document.querySelectorAll("${dialog} button")].map(button => button.textContent).join("|")`), 'Gravar e sair|Descartar|Ficar aqui')
  assert.match(await text(`${dialog} p`), /^O último gesto na linha do tempo se perde se você sair agora\.$/)
  await press('Ficar aqui', dialog)
  await press('Tentar de novo', '.pending-changes')
  await saved('v3 · Primeira')
  assert.deepEqual([await pieces(), await text('.pending-changes')], [1, ''])

  await page.evaluate('window.drop = true')
  await page.click('document.querySelector(".desk-actions [data-tool=redo]")')
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  await page.evaluate('window.go("?sequenceRevision=r1")')
  await page.until(`document.querySelector("${dialog}")`)
  await press('Gravar e sair', dialog)
  await page.until('location.search === "?sequenceRevision=r1"')
  assert.deepEqual(await page.evaluate('window.asked.map(({ operations }) => operations[0].op)'), ['undo', 'undo', 'redo', 'redo'])
})

test('the question goes away by itself when what was on its way is saved', { skip }, async () => {
  await open()
  await page.evaluate('window.hold = true')
  for (const tool of ['undo', 'redo', 'undo']) {
    await page.until(`document.querySelector(".desk-actions [data-tool=${tool}]:enabled")`)
    await page.click(`document.querySelector(".desk-actions [data-tool=${tool}]")`)
  }
  await page.evaluate('window.go("?sequenceRevision=r1")')
  await page.until(`document.querySelector("${dialog}")`)
  assert.match(await text(`${dialog} p`), /^Os 3 últimos gestos na linha do tempo se perdem se você sair agora\.$/)
  await page.evaluate('window.letGo()')
  await page.until(`!document.querySelector("${dialog}") && location.search === "?sequenceRevision=r1"`)
})

test('leaving stays when what was on its way is refused, with why, and nobody touched a button', { skip }, async () => {
  await open()
  await page.evaluate('window.hold = true; window.refuse = "Não dá para desfazer agora."')
  await undo()
  await page.evaluate('window.go("?sequenceRevision=r1")')
  await page.until(`document.querySelector("${dialog}")`)
  await page.evaluate('window.letGo()')
  await page.until(`!document.querySelector("${dialog}")`)
  assert.equal(await page.evaluate('location.search.includes("r1")'), false)
  assert.match(await text('.pending-changes [role=alert]'), /«Desfazer» não foi feito.*Não dá para desfazer agora/)
})

test('in «Versões», what came from undoing and redoing is folded', { skip }, async () => {
  await open()
  await undo()
  await saved('v3 · Primeira')
  await page.click('document.querySelector(".desk-actions [data-tool=redo]")')
  await saved('v4 · Versão 2')
  await press('Versões', '.desk-rail')
  assert.deepEqual(await page.evaluate('[...document.querySelectorAll(".sequence-history > ol > li")].map(item => item.querySelector("summary")?.textContent ?? item.querySelector("a").textContent)'),
    ['Desfazer e refazer · 2 versõesAtual: Versão 2', 'v2 · Versão 2', 'v1 · Primeira'])
  assert.equal(await page.evaluate('document.querySelector(".sequence-restored li a").checkVisibility()'), false)
  await page.click('document.querySelector(".sequence-restored summary")')
  assert.equal(await page.evaluate('document.querySelectorAll(".sequence-restored li a").length'), 2)
  assert.equal(await page.evaluate('document.querySelector(".sequence-restored li a").checkVisibility()'), true)
})
