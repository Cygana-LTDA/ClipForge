import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

/** Nobody loses what they did: the changes that wait stay until they are saved, taken away one by one or given up in so many words. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
/** `video`: where the recording is, in seconds. */
const open = async ({ rest = '', video = 0 } = {}) => {
  await page.open(`?n=w${++opened}${rest}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
  if (video) await page.evaluate(`(() => { const video = document.querySelector('.stage-source video'); video.currentTime = ${video}; video.dispatchEvent(new Event('seeked')) })()`)
}
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`)
const tool = (id: string, inside = '') => page.click(`document.querySelector(${JSON.stringify(`${inside} [data-tool="${id}"]`)})`)
/** The form that takes the exact time: it is on the shelf, and the bar does the same at once. */
const exact = async (id: string) => {
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await tool(id, '.desk-shelf')
}
const press = (name: string, inside = 'body') => page.click(`[...document.querySelectorAll(${JSON.stringify(`${inside} button`)})].find(button => button.textContent === ${JSON.stringify(name)})`)
const waiting = () => page.evaluate<number>('document.querySelectorAll(".pending-changes ol > li").length')
const seconds = (field: string) => page.evaluate<number>(`Number(document.querySelector('.sequence-options input[type=hidden][name=${field}]').value) / 30`)
const send = () => page.click('document.querySelector(".sequence-options button[type=submit]")')
const answered = () => page.until('!document.querySelector(".pending-changes [role=status]")?.textContent.includes("Vendo")')
async function split() {
  await exact('split-at')
  await send()
  await answered()
}
const dialog = '.leave-question[open]'

test('a network that failed blames no change, loses none, and tries again', { skip }, async () => {
  await open()
  await split()
  await page.evaluate('window.drop = true')
  await split()
  assert.equal(await waiting(), 2)
  assert.equal(await page.evaluate('document.querySelector(".pending-changes [data-refused]")'), null)
  assert.equal(await page.evaluate('document.querySelector(".pending-changes .primary").disabled'), true)
  await split()
  assert.equal(await waiting(), 3)
  await page.evaluate('window.drop = true')
  await page.click('document.querySelector(".pending-changes ol button")')
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  await press('Tentar de novo', '.pending-changes')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  assert.equal(await waiting(), 2)
  assert.deepEqual(await page.evaluate('window.asked.map(({ operations }) => operations.length)'), [1, 2, 3, 2, 2])
})

test('a refusal after a change is taken away does not blame the last one', { skip }, async () => {
  await open()
  await split()
  await split()
  await page.evaluate('window.refuse = "Falta o trecho."')
  await page.click('document.querySelector(".pending-changes ol button")')
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  assert.equal(await page.evaluate('document.querySelector(".pending-changes [data-refused]")'), null)
  assert.match(await text('.pending-changes'), /Tentar de novo/)
  await split()
  assert.equal(await waiting(), 2)
})

test('what a tool does in several steps is one change: named, taken away and refused together', { skip }, async () => {
  await open({ video: 4 })
  await split()
  await tool('insert', '.timeline-bar')
  await send()
  await page.until('document.querySelectorAll(".pending-changes ol > li").length === 2')
  await answered()
  assert.deepEqual(await page.evaluate('window.asked.at(-1).operations.map(step => step.op)'), ['split', 'insert'])
  await tool('undo', '.desk-actions')
  await page.until('window.asked.length === 3')
  assert.deepEqual(await page.evaluate('window.asked.at(-1).operations.map(step => step.op)'), ['split'])
  await answered()
  await page.evaluate('window.refuse = "Não cabe."')
  await tool('insert', '.timeline-bar')
  await send()
  await page.until('document.querySelector(".pending-changes [data-refused]")')
  assert.match(await text('.pending-changes [data-refused]'), /Inserir · em 0:04,0/)
  await split()
  assert.deepEqual(await page.evaluate('window.asked.at(-1).operations.map(step => step.op)'), ['split', 'split'])
})

test('going to another project asks first, and each answer does what it says', { skip }, async () => {
  await open()
  await split()
  await page.evaluate('window.go("/editing/outro?outro")')
  await page.until(`document.querySelector("${dialog}")`)
  assert.equal(await page.evaluate('document.activeElement.textContent'), 'Ficar aqui')
  await page.key('Escape')
  await page.until(`!document.querySelector("${dialog}")`)
  assert.deepEqual([await page.evaluate('location.search.includes("outro")'), await waiting()], [false, 1])
  // Another area is not leaving, nor is a link to this same version.
  await page.evaluate('window.go("#editing-review"); window.go("?sequenceRevision=r2#editing-sequence")')
  await page.settle()
  assert.deepEqual([await page.evaluate(`Boolean(document.querySelector("${dialog}"))`), await waiting()], [false, 1])

  await page.evaluate('window.go("?sequenceRevision=r1")')
  await page.until(`document.querySelector("${dialog}")`)
  await press('Descartar', dialog)
  await page.until('location.search === "?sequenceRevision=r1" && !document.querySelector(".pending-changes")')
  assert.deepEqual(await page.evaluate('window.asked.map(({ url }) => url)'), ['preview'])
})

test('«Aplicar» of the question saves and then goes where the person was going', { skip }, async () => {
  await open()
  await split()
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Versões")')
  await page.click('document.querySelector("[aria-label=\'Voltar à versão 1\']")')
  await page.until(`document.querySelector("${dialog}")`)
  await press('Aplicar', dialog)
  await page.until('location.search.includes("sequenceRevision=r1")')
  assert.deepEqual(await page.evaluate('window.asked.map(({ url }) => url)'), ['preview', 'apply'])
  assert.match(await text('.timeline-bar'), /v1 · Primeira/)
})

test('«Voltar» of the browser and closing the tab ask too, only while something waits', { skip }, async () => {
  const unload = () => page.evaluate<boolean>('window.dispatchEvent(new Event("beforeunload", { cancelable: true }))')
  await open()
  await page.evaluate('window.go("?sequenceRevision=r1"); window.go("?sequenceRevision=r2")')
  await page.until('document.querySelector(".timeline-bar [data-tool=split]")')
  assert.equal(await unload(), true)
  await split()
  assert.equal(await unload(), false)
  await page.evaluate('history.back()')
  await page.until(`document.querySelector("${dialog}")`)
  assert.equal(await page.evaluate('location.search'), '?sequenceRevision=r2')
  await press('Ficar aqui', dialog)
  assert.equal(await waiting(), 1)
  await page.evaluate('history.back()')
  await page.until(`document.querySelector("${dialog}")`)
  await press('Descartar', dialog)
  await page.until('location.search === "?sequenceRevision=r1"')
  assert.equal(await unload(), true)
})

test('reloading after another version was saved elsewhere asks, and says that these cannot be saved', { skip }, async () => {
  await open()
  await split()
  await page.evaluate('window.overtake()')
  await press('Aplicar', '.pending-changes')
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  await press('Recarregar as versões', '.pending-changes')
  await page.until(`document.querySelector("${dialog}")`)
  assert.match(await text(dialog), /Outra versão foi gravada/)
  assert.equal(await page.evaluate(`[...document.querySelectorAll("${dialog} button")].map(button => button.textContent).join("|")`), 'Descartar e abrir a nova|Ficar aqui')
  await press('Ficar aqui', dialog)
  assert.equal(await waiting(), 1)
  await press('Recarregar as versões', '.pending-changes')
  await page.until(`document.querySelector("${dialog}")`)
  await press('Descartar e abrir a nova', dialog)
  await page.until('/v3/.test(document.querySelector(".timeline-bar h3").textContent)')
  assert.equal(await waiting(), 0)
})

test('changing areas while it saves still ends on the version that was saved', { skip }, async () => {
  await open({ rest: '&sequenceRevision=r2' })
  await split()
  await page.evaluate('window.hold = true')
  await press('Aplicar', '.pending-changes')
  await page.evaluate('location.hash = "editing-review"')
  await page.settle()
  await page.evaluate('window.letGo()')
  await page.until('location.search.includes("sequenceRevision=r3")')
  assert.equal(await page.evaluate('location.hash'), '#editing-review')
  assert.match(await text('.timeline-bar h3'), /v3/)
  assert.equal(await page.evaluate('document.querySelector(".desk-actions [data-tool=undo]").disabled'), false)
})

test('the answer of the server takes the keyboard from nobody', { skip }, async () => {
  await open()
  await exact('split-at')
  await page.until('document.activeElement.matches(".sequence-form")')
  await page.evaluate('window.hold = true')
  await send()
  await page.until('document.activeElement.id === "sequence-batch"')
  await page.click('document.querySelector(".pending-actions input")')
  await page.evaluate('document.querySelector(".pending-actions input").select()')
  await page.write('Mi')
  await page.evaluate('window.letGo()')
  await answered()
  await page.write('nha')
  assert.equal(await page.evaluate('document.querySelector(".pending-actions input").value'), 'Minha')
})

test('a tool starts where the video is, on the piece that is there', { skip }, async () => {
  await open({ video: 12.5 })
  await exact('split-at')
  assert.equal(await seconds('atFrame'), 12.5)
  assert.match(await text('.sequence-options h3'), /Trecho 2/)
  await tool('insert', '.timeline-bar')
  assert.deepEqual([await seconds('atFrame'), await page.evaluate('document.querySelector("[name=placement]").value')], [12.5, 'ripple'])
  const inRail = (name: string) => page.click(`[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === ${JSON.stringify(name)})`)
  await inRail('Títulos')
  await tool('title', '.desk-shelf')
  assert.deepEqual([await seconds('titleStart'), await seconds('titleEnd')], [12.5, 15.5])
  await inRail('Zoom')
  await tool('zoom-punch', '.desk-shelf')
  assert.deepEqual([await seconds('atFrame'), await seconds('returnFrame')], [12.5, 487 / 30])
  await inRail('Legenda')
  await tool('put-caption', '.desk-shelf')
  assert.deepEqual([await seconds('fromFrame'), await seconds('toFrame')], [2.5, 5.5])
  // Out of the piece that the person chose, it is the middle of the piece, as before.
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=audio] .timeline-item")[2]')
  await page.evaluate(`(() => { const video = document.querySelector('.stage-source video'); video.currentTime = 1; video.dispatchEvent(new Event('seeked')) })()`)
  await exact('split-at')
  assert.equal(await seconds('atFrame'), 25)
})

test('with nothing chosen, the tool acts on the piece under the line of the timeline, also on another layer', { skip }, async () => {
  await open({ rest: '&twice', video: 12.5 })
  await exact('split-at')
  assert.deepEqual([Number(await page.evaluate('document.querySelector(".timeline-ruler input").value')), await seconds('atFrame')], [765, 25.5])
  assert.match(await text('.sequence-options h3'), /Trecho 1/)
})

test('a panel that comes back starts where the video is now, and keeps a time that the person typed', { skip }, async () => {
  const field = (name: string) => `document.querySelector('[data-panel=broll] input[type=hidden][name=${name}]')`
  const at = () => page.evaluate<number[]>(`[${field('startFrame')}, ${field('endFrame')}].map(input => Number(input.value) / 30)`)
  const shelf = () => page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "B-roll")')
  const elsewhere = async (video: number) => {
    await exact('split-at')
    await page.evaluate(`(() => { const video = document.querySelector('.stage-source video'); video.currentTime = ${video}; video.dispatchEvent(new Event('seeked')) })()`)
    await shelf()
  }
  await open({ video: 5 })
  await shelf()
  await page.until(field('startFrame'))
  assert.deepEqual(await at(), [5, 8])
  await elsewhere(15)
  assert.deepEqual(await at(), [15, 18])
  await page.evaluate(`(() => {
    const input = ${field('endFrame')}.closest('.time-field').querySelector('input[type=number]')
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, '20')
    input.dispatchEvent(new Event('input', { bubbles: true }))
  })()`)
  await elsewhere(25)
  assert.deepEqual(await at(), [15, 20])
})

test('the form keeps its name while the shelf shows something else', { skip }, async () => {
  await open()
  await exact('split-at')
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Títulos")')
  assert.equal(await text('.sequence-options h4'), 'Dividir num tempo exato')
})
