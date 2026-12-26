import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import type { Operation } from '../src/sequenceAssembly.ts'
import { browser, openPage } from './support/browserPage.ts'

/** The colour panel under real keys and a real mouse (docs/index.html#cor-tela). */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
if (browser) {
  before(async () => { page = await openPage('colorPanel.tsx') })
  after(() => page?.close())
}

const button = (words: string) => `[...document.querySelectorAll('button, summary')].find(item => item.textContent.trim() === ${JSON.stringify(words)} && item.checkVisibility())`
const named = (label: string) => `[...document.querySelectorAll('[aria-label]')].find(item => item.getAttribute('aria-label').startsWith(${JSON.stringify(label)}))`
const panel = 'document.querySelector("dialog.color-panel")'
const adjust = { version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { exposure: 1 } }] }
async function openPanel(grade?: object, more = '') {
  await page.open(`?grade=${encodeURIComponent(JSON.stringify(grade ?? null))}${more}`)
  await page.click(named('Abrir a cor do trecho 1'))
  await page.until(`${panel}?.open`)
}
const value = (label: string) => page.evaluate<string>(`${named(label)}.value`)
const undo = `${button('Desfazer')}.disabled`

test('Esc asks before it throws changes away, as many times as it is pressed', { skip }, async () => {
  await openPanel()
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  for (let time = 1; time <= 4; time++) {
    await page.key('Escape')
    assert.deepEqual(await page.evaluate(`[window.questions, ${panel}?.open]`), [time, true], `Esc ${time}`)
  }
})

test('a drag in the mesh is one step to undo, also from a point that was not the chosen one', { skip }, async () => {
  await openPanel({ version: 1, mathVersion: 1, layers: [{ id: 'malha', type: 'color-warper' }] })
  const middle = await page.middle('document.querySelector(".color-mesh-box")')
  const radius = await page.evaluate<number>('document.querySelector(".color-mesh-box").getBoundingClientRect().width / 2')
  // The fourth ring at 180°: 0.24 of chroma in a drawing that ends at 0.4.
  const at = (degrees: number) => ({ x: middle.x + .6 * radius * Math.cos(degrees * Math.PI / 180), y: middle.y - .6 * radius * Math.sin(degrees * Math.PI / 180) })
  await page.drag([180, 175, 170, 165, 160, 155].map(at))
  assert.ok(Math.abs(Number(await value('Giro do ponto')) + 25) <= 2, await value('Giro do ponto'))
  await page.key('z', { ctrl: true })
  assert.equal(await value('Giro do ponto'), '0')
  assert.equal(await page.evaluate(undo), true)
})

test('Ctrl+Z brings back the point of a curve that Delete took away, and the keyboard stays in the panel', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Curvas'))
  await page.click(button('Adicionar ponto'))
  await page.drag([await page.middle(named('Ponto 2 de 3'))])
  await page.key('Delete')
  assert.equal(await page.evaluate(`${named('Ponto 1 de')} === undefined`), true)
  assert.equal(await page.evaluate(`${panel}.contains(document.activeElement) && document.activeElement !== ${panel}`), true)
  await page.key('z', { ctrl: true })
  assert.equal(await page.evaluate(`${named('Ponto 2 de 3')} !== undefined`), true)
})

test('a click on the drawing makes a point that Delete takes away', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Curvas'))
  await page.click('document.querySelector(".color-plot-box")')
  await page.until(`${named('Ponto 2 de 3')} !== undefined`)
  await page.key('Delete')
  assert.equal(await page.evaluate(`${named('Ponto 1 de')} === undefined`), true)
})

type Asked = { url: string; body: { layers: { type: string }[] } }
const tables = () => page.evaluate<Asked[]>('window.asked.filter(item => item.url.includes("/color/table"))').then(asked =>
  asked.map(({ url, body }) => `${body.layers.map(layer => layer.type).join('+')} ${url.split('?')[1]}`))

test('the conversion waits for the person, goes to every segment and is not asked for again', { skip }, async () => {
  await openPanel(adjust, '&log')
  await page.until('document.body.textContent.includes("A câmera é Sony.")')
  assert.equal((await tables()).some(item => item.startsWith('log')), false)
  assert.equal(await page.evaluate(`${button('Converter os 3 trechos')}.disabled`), true)
  await page.evaluate(`(() => { const list = [...document.querySelectorAll('select')].find(item => [...item.options].some(option => option.value === 'v-log')); list.value = 'v-log'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.click(button('Converter os 3 trechos'))
  await page.until('document.querySelector(".color-status").textContent === "Prévia ao vivo" && window.asked.some(item => item.url.endsWith("frame=0") && item.body?.layers?.[0].type === "log")')
  const before = (await tables()).filter(item => item.startsWith('log'))
  assert.deepEqual(before, ['log frame=0&draft=true', 'log frame=0'])
  await page.click('[...document.querySelectorAll(".color-layers > ol > li")].at(-1).querySelector("button")')
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.key('ArrowUp')
  await page.until(`!${button('Gravar nova versão')}.disabled`)
  assert.deepEqual((await tables()).filter(item => item.startsWith('log')), before)
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length === 1')
  const [saved] = await page.evaluate<Extract<Operation, { op: 'finish-video' }>[][]>('window.saved')
  assert.deepEqual(saved.map(({ segmentId, settings }) => [segmentId, settings.grade!.layers.map(layer => layer.options?.profile ?? layer.type)]),
    [['a', ['v-log', 'adjust']], ['b', ['v-log']], ['c', ['v-log']]])
})

test('the colour of the sequence goes over the one of the segment, each with its own clock', { skip }, async () => {
  const moving = { ...adjust, layers: [{ id: 'a', type: 'adjust', keys: { exposure: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 80, value: 1, curve: 'linear' }] } }] }
  await page.open(`?grade=${encodeURIComponent(JSON.stringify(moving))}`)
  await page.click(button('Abrir a cor da sequência'))
  await page.until(`${panel}?.open`)
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.click(named('Animar: Exposição'))
  await page.evaluate(`(() => { const range = document.querySelector('.color-time input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(range, 30); range.dispatchEvent(new Event('input', { bubbles: true })) })()`)
  await page.until('window.asked.filter(item => item.url.includes("/color/table?frame=30")).length >= 2')
  await page.until(`!${button('Gravar nova versão')}.disabled`)
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length === 1')
  const [saved] = await page.evaluate<Operation[][]>('window.saved')
  assert.deepEqual(saved.map(operation => operation.op), ['grade-sequence'])
})

test('a segment that stopped taking the copy is not sent', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Copiar e exportar'))
  for (const index of [0, 1]) await page.click(`document.querySelectorAll('.color-copy input')[${index}]`)
  await page.click(button('Ajuste'))
  // An animation of 60 frames fits in the second segment and not in the third, which has 10.
  await page.click(named('Animar: Exposição'))
  await page.evaluate(`(() => { const range = document.querySelector('.color-time input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(range, 40); range.dispatchEvent(new Event('input', { bubbles: true })) })()`)
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.until(`!${button('Gravar nova versão')}.disabled`)
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length === 1')
  const saved = await page.evaluate<Operation[][]>('window.saved')
  assert.deepEqual(saved[0].map(operation => 'segmentId' in operation && operation.segmentId), ['a', 'b'])
})

test('a layer takes a name as it is written, and its block stays open', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Nome, força e mistura'))
  await page.click('document.querySelector(".color-blend input")')
  await page.key('a', { ctrl: true })
  await page.type('Céu mais frio')
  await page.key('Enter')
  assert.equal(await page.evaluate('document.querySelector(".color-layers li button").firstChild.textContent'), 'Céu mais frio')
  assert.equal(await page.evaluate('document.querySelector(".color-blend").open'), true)
})

test('the numbers of the wheels are seen whole', { skip }, async () => {
  await openPanel({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { liftRed: -.0371, liftGreen: -.1234, liftBlue: -.2222, lift: -.1111 } }] })
  await page.click(button('Rodas'))
  const cut = await page.evaluate<string[]>(`[...document.querySelectorAll('.color-wheel-numbers input')].filter(input => {
    const style = getComputedStyle(input), pen = document.createElement('canvas').getContext('2d'); pen.font = style.font
    // The arrows of the browser take their place even while they are hidden, unless the field has none.
    const arrows = style.appearance === 'textfield' ? 0 : 16
    return pen.measureText(input.value.replace('.', ',')).width > input.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - arrows
  }).map(input => input.value)`)
  assert.deepEqual(cut, [])
})
