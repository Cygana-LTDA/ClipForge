import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'
import { recordingAt } from './support/recording.ts'

/** The controls of the options and the stage: the hand on a control asks the server how it comes out, and letting go saves it once, with a name. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
async function open(rest = '') {
  await page.open(`?n=l${++opened}${rest}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
}
async function tool(rail: string, id: string) {
  await page.click(`[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === ${JSON.stringify(rail)})`)
  await page.click(`document.querySelector('.desk-shelf [data-tool="${id}"]')`)
  await page.until('document.querySelector(".sequence-options .form-live")')
}
const saves = () => page.evaluate<{ name: string; ops: string[] }[]>('window.asked.filter(({ url }) => url === "apply").map(({ name, operations }) => ({ name, ops: operations.map(({ op }) => op) }))')
const settled = () => page.until('!document.querySelector(".timeline-saving")')
const field = (name: string) => `document.querySelector(".sequence-options [name=${name}]")`
const value = (name: string) => page.evaluate<string>(`${field(name)}.value`)
const slider = (name: string) => `${field(name)}.closest(".number-field").querySelector("input[type=range]")`
/** Takes the slider of a field with the hand and carries it to its right end. */
async function carry(name: string) {
  const { x, y } = await page.middle(slider(name))
  const [left, width] = await page.evaluate<number[]>(`(() => { const box = ${slider(name)}.getBoundingClientRect(); return [box.left, box.width] })()`)
  await page.press({ x, y })
  await page.carry({ x: left + width - 2, y })
}

test('a slider shows what it does while it moves, and letting go saves one version, that «Desfazer» takes back', { skip }, async () => {
  await open()
  await tool('Som', 'mix-track')
  await page.evaluate(`void (${field('trackGain')}.mark = 1)`)
  await carry('trackGain')
  assert.equal(await value('trackGain'), '12')
  await page.until('window.asked.length > 0')
  assert.deepEqual(await saves(), [])
  await page.letGo()
  await page.until('window.asked.some(({ url }) => url === "apply")')
  await settled()
  assert.deepEqual(await saves(), [{ name: 'Volume da faixa', ops: ['mix-track'] }])
  assert.equal(await page.evaluate('window.saved().assembly.tracks[1].mix.gain'), 12)
  // The fields are the same ones, and nothing waits for a button.
  assert.deepEqual(await page.evaluate(`[${field('trackGain')}.mark, document.querySelector('.sequence-options button[type=submit]'), document.querySelector('.pending-changes')]`), [1, null, null])
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await settled()
  assert.equal(await value('trackGain'), '0')
})

test('Esc in the middle of a drag gives back the value of before, and nothing is saved', { skip }, async () => {
  await open()
  await tool('Som', 'mix-track')
  await carry('trackGain')
  await page.key('Escape')
  assert.equal(await value('trackGain'), '0')
  await page.carry({ x: 1200, y: 300 })
  assert.equal(await value('trackGain'), '0')
  await page.letGo()
  await page.settle()
  assert.deepEqual(await saves(), [])
})

test('several presses of the arrows are one version', { skip }, async () => {
  await open()
  await tool('Som', 'mix-track')
  await page.click(field('trackGain'))
  for (let press = 0; press < 4; press++) await page.key('ArrowUp')
  assert.deepEqual([await value('trackGain'), await saves()], ['4', []])
  await page.key('Tab')
  await page.until('window.asked.some(({ url }) => url === "apply")')
  await settled()
  assert.deepEqual([(await saves()).length, await page.evaluate('window.saved().assembly.tracks[1].mix.gain')], [1, 4])
})

test('what is written is saved when the field is left, and what comes next changes the same title', { skip }, async () => {
  await open()
  await tool('Títulos', 'title')
  await page.click(field('titleText'))
  await page.write('Olha')
  await page.until('window.asked.length > 0')
  assert.deepEqual(await saves(), [])
  await page.key('Tab')
  await page.until('window.saved().assembly.titles?.length === 1')
  await carry('titleSize')
  await page.letGo()
  await page.until('window.saved().assembly.titles[0].style.size === 140')
  assert.deepEqual(await page.evaluate('window.saved().assembly.titles.map(({ text }) => text)'), ['Olha'])
  assert.deepEqual((await saves()).map(({ ops }) => ops), [['put-title'], ['put-title']])
})

test('a ready choice is one version, of the piece that was chosen and not of the next one', { skip }, async () => {
  const fits = () => page.evaluate('window.saved().assembly.segments.map(entry => entry.videoFinish?.settings.fit ?? "")')
  const piece = (index: number) => page.click(`document.querySelectorAll('.timeline-lane[data-kind=video] .timeline-item')[${index}]`)
  await open()
  await piece(1)
  await tool('Encaixe', 'full-screen')
  await page.until('window.asked.some(({ url }) => url === "apply")')
  await settled()
  assert.deepEqual([(await saves()).length, await fits()], [1, ['', 'fill', '']])
  await piece(2)
  await page.until(`${field('fit')} || document.querySelector(".sequence-options select").value === "c"`)
  await page.settle()
  assert.deepEqual([(await saves()).length, await fits()], [1, ['', 'fill', '']])
})

test('a change that the server refuses is not saved, and the form says why', { skip }, async () => {
  await open()
  await tool('Som', 'mix-track')
  await page.click(field('trackMuted'))
  await settled()
  assert.equal((await saves()).length, 1)
  // The look while the box is pressed is the one refused first, so both are.
  await page.evaluate(`(() => { const ask = window.fetch; window.fetch = (url, init) => /preview$/.test(url) ? Promise.resolve(Response.json({ error: 'Operação 1: Assim não dá.' }, { status: 400 })) : ask(url, init) })()`)
  await page.click(field('trackMuted'))
  await page.until('document.querySelector(".sequence-options .sequence-form")?.textContent.includes("Assim não dá.")')
  assert.doesNotMatch(await page.evaluate('document.querySelector(".sequence-options .sequence-form").textContent'), /Operação 1/)
  assert.equal((await saves()).length, 1)
})

test('the cleaning of the voice, which only the render does, waits for «Aplicar», and the stage says so by its name', { skip }, async () => {
  const notices = () => page.evaluate<string>('document.querySelector(".stage-notices")?.textContent ?? ""')
  await open()
  assert.doesNotMatch(await notices(), /Limpeza da voz/)
  await tool('Som', 'mix-track')
  await page.click('document.querySelector(".voice-part input[type=checkbox]")')
  await page.until('document.querySelector(".sequence-options button[type=submit]")')
  assert.deepEqual(await saves(), [])
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  assert.match(await notices(), /Limpeza da voz/)
  await page.click('document.querySelector(".pending-changes .primary")')
  await page.until('window.asked.some(({ url }) => url === "apply")')
  assert.deepEqual((await saves()).map(({ ops }) => ops), [['mix-track']])
})

test('«Editado» and «Original» are at the same moment, and the space bar is of the video only outside a field', { skip }, async () => {
  const line = () => page.evaluate<number>('Number(document.querySelector(".timeline-ruler input").value)')
  const view = (name: string) => page.click(`[...document.querySelectorAll(".stage-views button")].find(button => button.textContent === ${JSON.stringify(name)})`)
  await open()
  assert.equal(await page.evaluate('document.querySelector(".stage-views [aria-pressed=true]").textContent'), 'Editado')
  await page.evaluate(`(() => { const line = document.querySelector('.timeline-ruler input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(line, 450); line.dispatchEvent(new Event('input', { bubbles: true })) })()`)
  await view('Original')
  assert.ok(Math.abs(await page.evaluate<number>('document.querySelector(".stage-source video").currentTime') - 15) < .05)
  await page.evaluate(recordingAt(7))
  await view('Editado')
  assert.equal(await line(), 210)
  await tool('Títulos', 'title')
  await page.click(field('titleText'))
  const playing = () => page.evaluate<boolean>('document.querySelector(".stage-play").textContent === "Pausar"')
  await page.write(' ')
  assert.equal(await playing(), false)
  await page.evaluate('document.activeElement.blur()')
  await page.key(' ')
  assert.equal(await playing(), true)
  await page.key(' ')
  assert.equal(await playing(), false)
})

test('with a slow server, what was let go holds the page and «Desfazer» takes it back, and so does a text with the cursor in it', { skip }, async () => {
  const closing = () => page.evaluate('(() => { const leave = new Event("beforeunload", { cancelable: true }); window.dispatchEvent(leave); return leave.defaultPrevented })()')
  await open()
  await tool('Som', 'mix-track')
  assert.equal(await closing(), false)
  await page.evaluate('window.hold = true')
  await carry('trackGain')
  await page.letGo()
  assert.equal(await closing(), true)
  await page.click('document.querySelector(".desk-actions [data-tool=undo]")')
  await page.evaluate('window.letGo()')
  await settled()
  assert.deepEqual((await saves()).map(({ ops }) => ops), [['mix-track'], ['undo']])
  assert.equal(await closing(), false)
  await tool('Títulos', 'title')
  await page.click(field('titleText'))
  await page.write('Olha')
  assert.deepEqual([await closing(), (await saves()).length], [true, 2])
  // Nobody left the field, and the browser never says that «Voltar» is coming.
  await page.evaluate('window.hold = true')
  await page.evaluate('window.go("http://page/library")')
  await page.until('document.querySelector(".leave-question")')
  await page.evaluate('window.letGo()')
  await page.until('window.saved().assembly.titles?.length === 1')
  assert.equal(await page.evaluate('window.saved().assembly.titles[0].text'), 'Olha')
})
