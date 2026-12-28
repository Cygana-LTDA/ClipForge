import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import type { Operation } from '../src/sequence/base/sequenceAssembly.ts'
import { browser, openPage } from './support/browserPage.ts'

/** The colour panel under real keys and a real mouse (docs/index.html#cor-tela). */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'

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
if (browser) {
  // Here and not in `before`, whose time enters the first test. The panel opens once for the same reason: the first time takes the browser twice as long.
  page = await openPage('colorPanel.tsx')
  after(() => page.close())
  await openPanel()
}

test('Esc asks before it throws changes away, as many times as it is pressed', { skip }, async () => {
  await openPanel()
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  for (let time = 1; time <= 4; time++) {
    await page.key('Escape')
    assert.deepEqual(await page.evaluate(`[window.questions, ${panel}?.open]`), [time, true], `Esc ${time}`)
  }
})

test('nothing changes while the version is being saved, because the panel closes with it', { skip }, async () => {
  await openPanel(adjust, '&saving')
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  const before = await value('Exposição')
  await page.click(button('Gravar nova versão'))
  await page.until('window.endSave')
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  assert.equal(await value('Exposição'), before)
  // Refused, the panel is as it was and can be used again.
  await page.evaluate('window.endSave(new Error("A sequência mudou em outra janela."))')
  await page.until('document.querySelector(".color-error")')
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.key('ArrowUp')
  assert.notEqual(await value('Exposição'), before)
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

/** What a field of numbers shows, which is not its `value`: that one always has a point. */
const shown = (field: string) => `(${field}.select(), getSelection().toString())`

/** A field that keeps `Number(value)` and shows it again at each letter: what the field says halfway is what it becomes. */
async function numbersAreKept(there: Awaited<ReturnType<typeof openPage>>, comma: string) {
  const field = 'document.querySelector("#kept")'
  const is = async (text: string) => {
    assert.equal(await there.evaluate('document.querySelector("#number").textContent'), text.replace(',', '.'))
    assert.equal(await there.evaluate(shown(field)), text.replace(',', comma))
  }
  for (const text of ['1,5', '0,35', '12,25']) {
    await there.evaluate(`${field}.focus(), ${field}.select()`)
    await there.write(text)
    await is(text)
  }
  // A digit less, and then a comma in the middle of a number that was already there.
  await there.evaluate(`${field}.select(), getSelection().collapseToEnd()`)
  await there.key('Backspace')
  await is('12,2')
  await there.evaluate(`${field}.focus(), ${field}.select()`)
  await there.write('125')
  await there.key('Home')
  await there.key('ArrowRight')
  await there.write(',')
  await is('1,25')
}

test('a comma stays as it was typed in a browser in Portuguese, which reads it', { skip }, async () => {
  const stays = async (field: string) => {
    await page.evaluate(`${field}.focus(), ${field}.select()`)
    await page.write('-0,7')
    assert.equal(await page.evaluate(shown(field)), '-0,7')
    assert.equal(await page.evaluate(`${field}.value`), '-0.7')
    await page.evaluate(`${field}.blur()`)
    await page.settle()
    assert.equal(await page.evaluate(shown(field)), '-0,7')
  }
  // One that only the browser touches, before the panel covers it, and the one of the colour, which writes its number again at each letter.
  await page.open(`?grade=${encodeURIComponent(JSON.stringify(adjust))}`)
  await stays('document.querySelector("#other")')
  await numbersAreKept(page, ',')
  await page.click(named('Abrir a cor do trecho 1'))
  await page.until(`${panel}?.open`)
  await stays(named('Exposição (Exposure), valor'))
})

test('a comma is the decimal point also in a browser in English, which would swallow it', { skip }, async () => {
  const english = await openPage('colorPanel.tsx', { lang: 'en-US' })
  try {
    await english.open(`?grade=${encodeURIComponent(JSON.stringify(adjust))}`)
    // Every number of Edição, and not only the ones of the colour.
    await english.evaluate('document.querySelector("#other").focus()')
    await english.write('1,5')
    assert.equal(await english.evaluate('document.querySelector("#other").value'), '1.5')
    await numbersAreKept(english, '.')
    await english.click(named('Abrir a cor do trecho 1'))
    const field = named('Exposição (Exposure), valor')
    await english.until(field)
    await english.evaluate(`${field}.focus(), ${field}.select()`)
    await english.write('-0,5')
    assert.equal(await english.evaluate(`${field}.value`), '-0.5')
    assert.equal(await english.evaluate(shown(field)), '-0.5')
  } finally { await english.close() }
})

test('the frame of a key is the one that was written, and not the one of each digit on the way', { skip }, async () => {
  const moving = (frames: number[]) => ({ ...adjust, layers: [{ id: 'a', type: 'adjust', keys: { exposure: frames.map((frame, index) => ({ frame, value: index, curve: 'linear' })) } }] })
  await openPanel(moving([0, 30, 60]))
  const field = 'document.querySelectorAll(".color-key input")[4]'
  await page.evaluate(`${field}.focus(), ${field}.select()`)
  await page.write('15')
  await page.key('Enter')
  const frames = () => page.evaluate<string[]>('[...document.querySelectorAll(".color-key")].map(item => item.querySelectorAll("input")[0].value + ":" + item.querySelectorAll("input")[1].value)')
  assert.deepEqual(await frames(), ['0:0', '15:2', '30:1'])
  // One step to undo, and a frame past the end stops at the last one of the segment.
  await page.click(button('Desfazer'))
  assert.equal(await page.evaluate(undo), true)
  await page.evaluate(`${field}.focus(), ${field}.select()`)
  await page.write('500')
  await page.click(named('Exposição'))
  assert.equal((await frames())[2], '89:2')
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
  // A second key: with one alone nothing moves, and the frame does not matter. The click puts the control back in the middle, so it takes two steps to differ.
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.key('ArrowUp')
  await page.until('new Set(window.asked.filter(item => item.url.includes("/color/table?frame=30")).map(item => item.body.layers[0].id)).size === 2')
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

// ---- The automatic colour ----

const measured = () => page.evaluate<{ url: string; body: { segments: { segmentId: string; grade: { layers: { id: string }[] }; regions?: object[] }[]; reference?: { segmentId: string } } }[]>(
  'window.asked.filter(item => /color\\/(auto|match|skin)$/.test(item.url))')
const answered = () => page.until('document.querySelector(".color-answer")')
const layersOf = () => page.evaluate<number>('document.querySelectorAll(".color-layers ol li").length')

test('a proposal changes nothing until it is accepted, and is one step to undo in every segment', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Corrigir (Auto Color)'))
  await page.click('[...document.querySelectorAll(".color-targets label")].find(item => item.textContent === "Todos")')
  await page.click(button('Medir e propor'))
  await answered()
  assert.deepEqual((await measured()).map(({ body }) => body.segments.map(({ segmentId, grade }) => [segmentId, grade.layers.length]).flat()), [['a', 1], ['b', 0], ['c', 0]])
  assert.match(await page.evaluate<string>('document.querySelector(".color-answer").textContent'), /A imagem está quente\. Confiança média \(50%\).*Nota de proposed\./)
  assert.equal(await page.evaluate(undo), true)
  await page.click(button('Aceitar em 3 trechos'))
  assert.equal(await layersOf(), 2)
  await page.until('document.body.textContent.includes("Alterações não gravadas em 3 trechos")')
  await page.click(button('Desfazer'))
  assert.equal(await page.evaluate('document.body.textContent.includes("Sem alterações")'), true)
  await page.click(button('Refazer'))
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length')
  const saved = await page.evaluate<{ segmentId: string; settings: { grade: { layers: { id: string; name?: string }[] } } }[]>('window.saved[0]')
  assert.deepEqual(saved.map(({ segmentId, settings }) => [segmentId, settings.grade.layers.map(({ id }) => id).join()]), [['a', 'auto,correcao'], ['b', 'auto'], ['c', 'auto']])
  assert.equal(saved[0].settings.grade.layers[0].name, 'Correção automática')
})

test('a number changed in the proposal is the one that is accepted, and what is thrown away leaves nothing', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(button('Medir e propor'))
  await answered()
  await page.click(named('Temperatura'))
  await page.key('ArrowUp')
  await page.until('document.querySelector(".color-answer").textContent.includes("a proposta era")')
  const chosen = await value('Temperatura')
  await page.click(button('Aceitar'))
  assert.equal(await value('Temperatura'), chosen)
  await page.key('z', { ctrl: true })
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(button('Medir e propor'))
  await answered()
  await page.click(button('Descartar'))
  assert.deepEqual([await layersOf(), await page.evaluate(undo)], [1, true])
})

test('cancelling a reading, by the button or by Esc, ends the request and leaves the panel open', { skip }, async () => {
  await openPanel(adjust, '&auto=slow')
  await page.click(button('Corrigir (Auto Color)'))
  for (const [index, stop] of [() => page.click('document.querySelector(".color-running button")'), () => page.key('Escape')].entries()) {
    await page.click(button('Medir e propor'))
    await page.until('document.querySelector(".color-running progress")')
    await stop()
    await page.until(`window.stopped === ${index + 1} && ${button('Medir e propor')}`)
  }
  assert.deepEqual(await page.evaluate(`[${panel}.open, window.questions, document.querySelector('.color-answer')]`), [true, 0, null])
})

test('a proposal that was not accepted, or a face being followed, is not left behind without a question', { skip }, async () => {
  await openPanel(adjust)
  await page.click(named('Exposição'))
  await page.key('ArrowUp')
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(button('Medir e propor'))
  await answered()
  for (const [index, words] of ['Gravar nova versão', 'Adicionar ao lote', 'Fechar'].entries()) {
    await page.click(`document.querySelector('.color-actions').children[${2 - index}]`)
    assert.deepEqual(await page.evaluate(`[window.questions, window.saved.length, ${panel}?.open]`), [index + 1, 0, true], words)
  }
  await openPanel(masked({ id: 'j', type: 'ellipse' }), '&stuck')
  await page.until('document.querySelector(".color-window")')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('window.asked.some(item => item.url.endsWith("/reviews"))')
  await page.click(button('Fechar'))
  assert.deepEqual(await page.evaluate(`[window.questions, ${panel}?.open]`), [1, true])
})

test('the marks of a match are made with the keyboard, on the two segments, and go in the request', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Igualar (Color Match)'))
  assert.equal(await page.evaluate(`${button('Comparar e propor')}.disabled`), true)
  await page.evaluate(`(() => { const list = document.querySelector('.color-auto select'); list.value = 'b'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  assert.equal(await page.evaluate('document.querySelector(".color-auto").textContent.includes("Marque a pele")'), true)
  await page.click(named('Marcar a pele, 1'))
  await page.until('document.querySelectorAll(".color-marker img").length === 2')
  assert.equal(await page.evaluate(`${button('Usar as duas marcas')}.disabled`), true)
  for (const index of [0, 1]) {
    await page.click(`[...document.querySelectorAll('.color-mark-pane')][${index}].querySelector('.color-row button')`)
    await page.until(`document.querySelectorAll('.color-mark-pane')[${index}].contains(document.activeElement)`)
    await page.key('ArrowRight')
  }
  await page.click(button('Usar as duas marcas'))
  await page.click(button('Comparar e propor'))
  await answered()
  const [{ body }] = await measured()
  assert.equal(body.reference?.segmentId, 'b')
  const box = { x: .46, y: .45, width: .1, height: .1 }
  // «b» begins at frame 90 and lasts 60: its middle. The open one is at its first.
  assert.deepEqual(body.segments[0].regions, [{ subject: 'same-person', name: 'Pele 1', reference: { ...box, frame: 120 }, shot: { ...box, frame: 0 } }])
})

test('the picture of the reference has its place before it arrives, so that no button runs from under a click', { skip }, async () => {
  await openPanel(adjust, '&still=120')
  await page.click(button('Igualar (Color Match)'))
  await page.evaluate(`(() => { const list = document.querySelector('.color-auto select'); list.value = 'b'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.until('window.endStill && document.querySelector(".color-still")')
  const top = () => page.evaluate<number>(`${named('Marcar a pele, 1')}.getBoundingClientRect().top`)
  const waiting = await top()
  assert.equal(await page.evaluate('document.querySelector(".color-still").textContent.includes("Carregando a imagem")'), true)
  await page.evaluate('window.endStill()')
  await page.until('document.querySelector(".color-still img")?.naturalHeight')
  assert.equal(await top(), waiting)
})

const pick = (label: string, option: string) => page.until(`(() => {
  const list = [...document.querySelectorAll('.color-auto label')].find(item => item.firstChild.textContent === ${JSON.stringify(label)})?.querySelector('select')
  if (![...list?.options ?? []].some(item => item.value === ${JSON.stringify(option)})) return false
  list.value = ${JSON.stringify(option)}; list.dispatchEvent(new Event('change', { bubbles: true })); return true })()`)
const elsewhere = () => page.click('[...document.querySelectorAll(".color-targets label")].find(item => item.textContent.startsWith("Em outro projeto"))')

test('the reference may be in another project: its picture has the colours it has there, and the request names its version', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Igualar (Color Match)'))
  await elsewhere()
  await pick('Projeto', 'q')
  assert.deepEqual(await page.evaluate('[...document.querySelectorAll(".color-auto label")].find(item => item.firstChild.textContent === "Projeto").querySelector("select").options.length'), 3)
  await pick('Qual trecho está com a cor certa?', 'x')
  await page.until('document.querySelector(".color-still img")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-auto").textContent'), /Cor certa: 1 · Trecho x, de Câmera B/)
  await page.click(named('Marcar outra coisa, 1'))
  await page.until('document.querySelectorAll(".color-marker img").length === 2')
  for (const index of [0, 1]) await page.click(`[...document.querySelectorAll('.color-mark-pane')][${index}].querySelector('.color-row button')`)
  await page.click(button('Usar as duas marcas'))
  await page.click(button('Comparar e propor'))
  await answered()
  const [{ body }] = await measured()
  assert.deepEqual(body.reference, { projectId: 'q', revisionId: 'q2', segmentId: 'x' })
  const box = { x: .45, y: .45, width: .1, height: .1 }
  assert.deepEqual(body.segments[0].regions, [{ subject: 'same-thing', name: 'Marca 1', reference: { ...box, frame: 60 }, shot: { ...box, frame: 0 } }])
  const pictures = await page.evaluate<{ url: string; body: { segment: { layers: { id: string }[] }; sequence: { layers: { id: string }[] } } }[]>('window.asked.filter(item => item.url.includes("/projects/q/") && item.url.includes("/color/frame"))')
  assert.ok(pictures.length >= 2 && pictures.every(item => item.url === '/projects/q/sequence/revisions/q2/segments/x/color/frame?frame=60&clock=47'), JSON.stringify(pictures))
  assert.deepEqual([pictures[0].body.segment.layers[0].id, pictures[0].body.sequence.layers[0].id], ['dela', 'visual'])
  // Back from the answer, the choice is still there, and the proposal is accepted as any other.
  await page.click(button('Mudar as marcas'))
  await page.until('document.querySelector(".color-still img") && document.querySelector(".color-pairs li")')
  await page.click(button('Comparar e propor'))
  await answered()
  await page.click(button('Aceitar'))
  assert.equal(await layersOf(), 2)
  assert.deepEqual(await page.evaluate('window.asked.filter(item => item.url.startsWith("/projects/q/") && item.body && !item.url.includes("/color/frame"))'), [])
})

test('a recording of another project that is not converted is said before anything is marked, and an empty project says so', { skip }, async () => {
  await openPanel(adjust, '&hdr')
  await page.click(button('Igualar (Color Match)'))
  await elsewhere()
  await pick('Projeto', 'v')
  await page.until('document.querySelector(".color-auto").textContent.includes("ainda não tem uma versão gravada")')
  await pick('Projeto', 'q')
  await pick('Qual trecho está com a cor certa?', 'x')
  await page.until('document.querySelector(".color-auto").textContent.includes("Falta converter essa gravação. O arquivo declara HDR (HLG).")')
  assert.deepEqual(await page.evaluate(`[${button('Comparar e propor')}.disabled, document.querySelector('.color-still')]`), [true, null])
  await pick('Versão', 'q1')
  await pick('Qual trecho está com a cor certa?', 'x')
  await page.until('document.querySelector(".color-still img")')
  assert.equal(await page.evaluate(`${button('Comparar e propor')}.disabled`), false)
})

test('a recording that looks like Log is a reference only when the person says that it is not', { skip }, async () => {
  await openPanel(adjust, '&wide')
  await page.click(button('Igualar (Color Match)'))
  await elsewhere()
  await pick('Projeto', 'q')
  await pick('Qual trecho está com a cor certa?', 'x')
  await page.until('document.querySelector(".color-auto").textContent.includes("Essa gravação parece Log. A câmera é ARRI.") && document.querySelector(".color-card .color-still img")')
  assert.equal(await page.evaluate(`${button('Comparar e propor')}.disabled`), true)
  await page.click('[...document.querySelectorAll(".color-card label")].find(item => item.textContent.startsWith("Quem gravou disse"))')
  await page.click(button('Comparar e propor'))
  await answered()
  assert.deepEqual((await measured())[0].body.reference, { projectId: 'q', revisionId: 'q2', segmentId: 'x', notLog: true })
})

test('Esc leaves the marker first and the keyboard goes back to the button that opened it', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(named('Marcar: Pele'))
  await page.until('document.querySelector(".color-marker img")')
  await page.key('Escape')
  await page.until(`!document.querySelector('.color-marker') && document.activeElement === ${named('Marcar: Pele')}`)
  assert.equal(await page.evaluate(`${panel}.open`), true)
})

test('a recording that needs to be converted is converted and measured again, in one step', { skip }, async () => {
  await openPanel(adjust, '&auto=convert')
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(button('Medir e propor'))
  await page.click(button('Converter e medir de novo'))
  await page.until('document.querySelector(".color-reasons")')
  assert.deepEqual((await measured()).map(({ body }) => body.segments[0].grade.layers.length), [1, 2])
  await page.click(button('Aceitar'))
  assert.equal(await layersOf(), 3)
})

for (const [status, words, more] of [['nothing', 'Nada a mudar', 'Fechar'], ['not-comparable', 'Não dá para comparar', 'Marcar nos dois trechos'], ['failed', 'Não deu para medir', 'Medir de novo']]) {
  test(`the answer «${status}» says what it is and always shows its notes`, { skip }, async () => {
    await openPanel(adjust, `&auto=${status}`)
    await page.click(button('Corrigir (Auto Color)'))
    await page.click(button('Medir e propor'))
    await answered()
    const text = await page.evaluate<string>('document.querySelector(".color-answer").textContent')
    assert.ok(text.includes(words) && text.includes(`Nota de ${status}.`), text)
    assert.equal(await page.evaluate(`Boolean(${button(more)}) && !${button('Aceitar')}`), true, status)
  })
}

test('a recording that may be Log is said to be so, and the way to the camera is one click', { skip }, async () => {
  await openPanel(adjust, '&auto=log&log')
  await page.click(button('Corrigir (Auto Color)'))
  await page.click(button('Medir e propor'))
  await answered()
  await page.click(button('Escolher a câmera'))
  await page.until('document.activeElement?.tagName === "SELECT" && document.activeElement.closest(".color-recorded")')
  assert.equal(await page.evaluate(undo), true)
})

// ---- Halation and grain ----

const effect = (words: string) => `[...document.querySelectorAll('.color-effect label')].find(item => item.textContent.startsWith(${JSON.stringify(words)}))`
const openEffects = () => page.click('document.querySelector(".color-effects > summary")')

test('halation and grain say that the live preview leaves them out and what the grain costs, and are saved without a layer', { skip }, async () => {
  await openPanel()
  await openEffects()
  await page.click(effect('Halo'))
  await page.until('document.querySelector(".color-missing")?.textContent.includes("não mostra o halo.")')
  await page.click(effect('Grão'))
  await page.until('document.querySelector(".color-missing").textContent.includes("o halo nem o grão") && document.querySelector(".color-finish").textContent.includes("O arquivo cresce.")')
  await page.click(named('Força do halo'))
  await page.key('ArrowUp')
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length === 1')
  const [[{ settings: { grade } }]] = await page.evaluate<Extract<Operation, { op: 'finish-video' }>[][]>('window.saved')
  assert.deepEqual([grade!.layers, Object.keys(grade!.halation!.values!), grade!.grain], [[], ['strength'], { enabled: true }])
})

test('the frame of the finished video is asked for with both colours, and the live preview comes back', { skip }, async () => {
  await openPanel({ ...adjust, halation: { enabled: true } })
  await page.until(button('Ver como sai no vídeo'))
  await page.click(button('Ver como sai no vídeo'))
  await page.until('document.querySelector(".color-finished img")')
  const [final] = await page.evaluate<{ url: string; body: { segment: { halation: object }; sequence: null } }[]>('window.asked.filter(item => item.url.includes("final=true"))')
  assert.deepEqual([final.url.includes('clock='), Boolean(final.body.segment.halation), final.body.sequence], [false, true, null])
  await page.click(button('Voltar à prévia ao vivo'))
  assert.equal(await page.evaluate('document.querySelector(".color-finished")'), null)
})

test('with grain in the whole sequence, a segment takes it, has its own or refuses it', { skip }, async () => {
  const whole = { version: 1, mathVersion: 1, layers: [], grain: { enabled: true } }
  await openPanel(undefined, `&whole=${encodeURIComponent(JSON.stringify(whole))}`)
  await page.until('document.querySelector(".color-missing")?.textContent.includes("o grão")')
  await openEffects()
  assert.equal(await page.evaluate(`${effect('O mesmo da sequência')}.control.checked`), true)
  await page.click(effect('Este trecho sempre sem grão'))
  await page.until('!document.querySelector(".color-missing")')
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length === 1')
  assert.deepEqual(await page.evaluate('window.saved[0][0].settings.grade.grain'), { enabled: false })
})

test('a refusal because of the halation says what to do in the words of the screen', { skip }, async () => {
  await openPanel({ ...adjust, layers: [...adjust.layers, { id: 'x', type: 'adjust', name: 'Por cima', input: 'base', values: { tint: 4 } }] })
  await openEffects()
  await page.click(effect('Halo'))
  await page.until('document.querySelector(".color-refusal")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-refusal").textContent'), /«Por cima» não pode ler a imagem original/)
  await page.click(button('Desligar o halo'))
  await page.until('!document.querySelector(".color-refusal")')
})

// ---- Masks ----

type Mask = { parts: { id: string; type: string; combine?: string; values?: Record<string, number>; keys?: Record<string, { frame: number; value: number }[]>; points?: object[]; unseen?: object[] }[]; invert?: boolean }
const masked = (...parts: object[]) => ({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { exposure: 1 }, mask: { parts } }] })
const choice = (words: string) => `[...document.querySelectorAll('.color-mask li button')].find(item => item.textContent.startsWith(${JSON.stringify(words)}) && item.checkVisibility())`
const openMask = () => page.click('document.querySelector(".color-mask > summary")')
async function savedMask(): Promise<Mask> {
  await page.click(button('Gravar nova versão'))
  await page.until('window.saved.length')
  return page.evaluate<Mask>('window.saved.at(-1)[0].settings.grade.layers.at(-1).mask')
}
const inPicture = async (places: [number, number][]) => {
  const box = await page.evaluate<{ x: number; y: number; width: number; height: number }>('document.querySelector(".color-picture").getBoundingClientRect().toJSON()')
  return places.map(([x, y]) => ({ x: box.x + x * box.width, y: box.y + y * box.height }))
}
const close = (actual: number | undefined, wanted: number) => assert.ok(Math.abs(actual! - wanted) < .02, `${actual} e não ${wanted}`)

test('a window is drawn over the picture, moves with the mouse and the arrows, and each of these is one step to undo', { skip }, async () => {
  await openPanel(adjust)
  await openMask()
  await page.click(choice('Janela redonda'))
  await page.until('document.querySelector(".color-window[data-drawing]")')
  await page.drag(await inPicture([[.2, .2], [.3, .4], [.5, .6]]))
  await page.until('!document.querySelector(".color-window[data-drawing]")')
  // By the inside of the window, away from every handle.
  await page.drag(await inPicture([[.3, .35], [.4, .4], [.45, .4]]))
  await page.key('ArrowRight', { shift: true })
  const { parts: [part] } = await savedMask()
  for (const [name, wanted] of Object.entries({ x: .55, y: .45, width: .3, height: .4 })) close(part.values![name] ?? .4, wanted) // .4 is the size of the contract, which is not written.
  for (const x of [.5, .35]) {
    await page.click(button('Desfazer'))
    close(await page.evaluate<number>(`${named('Mover: Janela redonda')}.getAttribute('aria-valuenow') / 100`), x)
  }
})

test('the parts are joined, turned over and taken away, and the mask is seen in black and white', { skip }, async () => {
  await openPanel(masked({ id: 'j', type: 'ellipse' }))
  await page.click(button('Juntar outra parte'))
  await page.click(choice('Janela de pontos'))
  await page.key('Escape')
  await page.evaluate(`(() => { const list = document.querySelector('.color-part select'); list.value = 'subtract'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.click(button('Mais um ponto'))
  await page.click(named('Ponto 1 de 5'))
  await page.key('Delete')
  await page.click(`document.querySelector('.color-mask > .assembly-check input')`)
  await page.click(button('Ver a máscara'))
  await page.until('document.querySelector(".color-mask-picture p")?.textContent.startsWith("Máscara:")')
  const mask = await savedMask()
  assert.deepEqual([mask.invert, mask.parts.map(({ type, combine, points }) => [type, combine, points?.length])], [true, [['ellipse', undefined, undefined], ['polygon', 'subtract', 4]]])
  await page.click(named('Tirar da máscara: Janela redonda'))
  assert.equal(await page.evaluate('document.querySelectorAll(".color-parts li").length'), 1)
  await page.click(button('Tirar a máscara'))
  assert.equal(await page.evaluate('document.querySelector(".color-window, .color-mask-picture")'), null)
})

test('the dropper of a range reads the picture and puts the colour that was pointed at', { skip }, async () => {
  await openPanel(adjust)
  await openMask()
  await page.click(choice('Faixa de cor'))
  await page.until('document.querySelector(".color-picture[data-dropping] .drag-handle")')
  await page.click(button('Usar o ponto marcado'))
  await page.until('document.querySelector(".color-part .color-white p").textContent.startsWith("Faixa posta")')
  assert.deepEqual((await savedMask()).parts, [{ id: 'faixa-de-cor', type: 'range', values: { hueStart: 100, hueEnd: 140 } }])
})

test('a dropper that was given up changes nothing when its answer arrives', { skip }, async () => {
  await openPanel(adjust, '&picking')
  await openMask()
  await page.click(choice('Faixa de cor'))
  await page.until('document.querySelector(".color-picture[data-dropping] .drag-handle")')
  await page.click(button('Usar o ponto marcado'))
  await page.until('window.endPick')
  await page.key('Escape')
  await page.evaluate('window.endPick()')
  await page.settle()
  assert.deepEqual((await savedMask()).parts, [{ id: 'faixa-de-cor', type: 'range' }])
})

test('in motion the panel says what it leaves out, and a dropper waits for the still picture', { skip }, async () => {
  await openPanel({ ...adjust, halation: { enabled: true } }, '&video')
  await page.until('document.querySelector(".color-missing")')
  await page.click(button('Ver em movimento'))
  await page.until(`${button('Pausar')} && document.querySelector('.color-time output').textContent.startsWith('30 ')`)
  assert.match(await page.evaluate<string>('document.querySelector(".color-missing")?.textContent ?? ""'), /Em movimento, .* não mostra o halo/)
  await page.click(button('Conta-gotas do branco'))
  await page.until('window.endPicture && document.querySelector(".color-picture[data-dropping] .drag-handle")')
  // What is in the hand is still the picture of before it played.
  const asked = () => page.evaluate<number>('window.asked.filter(({ url }) => url.includes("/color/white")).length')
  await page.click(button('Usar o ponto marcado'))
  await page.settle()
  assert.equal(await asked(), 0)
  await page.evaluate('window.endPicture()')
  await page.until('window.asked.some(({ url }) => url.includes("/color/white"))')
})

test('giving up the preparation of the light video stops it on the server, and it can be asked for again', { skip }, async () => {
  await openPanel(adjust, '&stuck')
  const asked = (end: string) => `window.asked.filter(({ url }) => url.endsWith(${JSON.stringify(end)})).length`
  for (let time = 1; time <= 2; time++) {
    await page.click(button('Ver em movimento'))
    await page.until(`${button('Cancelar o preparo')} && ${asked('/reviews')} === ${time}`)
    await page.click(button('Cancelar o preparo'))
    await page.until(`${asked('/jobs/color-source/cancel')} === ${time}`)
    assert.equal(await page.evaluate(`Boolean(${button('Cancelar o preparo')})`), false)
  }
  assert.equal(await page.evaluate(`${button('Ver em movimento')}.disabled`), false)
})

test('a server that does not take the cancelling is said, by the light video and by the work of a mask', { skip }, async () => {
  const words = 'Não deu para cancelar, e o trabalho continua no computador até terminar. Motivo: O banco está ocupado.'
  await openPanel(adjust, '&stuck&deaf')
  await page.click(button('Ver em movimento'))
  await page.click(button('Cancelar o preparo'))
  await page.until(`document.querySelector(".color-preview").textContent.includes(${JSON.stringify(words)})`)
  await openPanel(masked({ id: 'p', type: 'person' }), '&stuck&deaf')
  await page.click(button('Recortar a pessoa'))
  await page.until('document.querySelector(".color-running button")')
  await page.click('document.querySelector(".color-running button")')
  await page.until(`document.querySelector(".color-bad")?.textContent === ${JSON.stringify(words)}`)
})

test('the border of a range of colour is also said to be approximate', { skip }, async () => {
  await openPanel(masked({ id: 'f', type: 'range', values: { hueStart: 20, hueEnd: 80 } }))
  await page.until('document.querySelector(".color-status").textContent === "Prévia ao vivo"')
  assert.match(await page.evaluate<string>('document.querySelector(".color-missing")?.textContent ?? ""'), /A borda da máscara é aproximada/)
})

test('in a narrow window the frame of the segment can still be chosen', { skip }, async () => {
  await openPanel()
  try {
    for (const width of [400, 640]) {
      await page.resize({ width, height: 800 })
      const slider = await page.evaluate<number>('document.querySelector(".color-time input").getBoundingClientRect().width')
      assert.ok(slider >= 150, `${width}: ${slider}`)
    }
  } finally { await page.resize() }
})

test('a panel that closed gives the graphics card back', { skip }, async () => {
  await page.open('')
  await page.evaluate(`(() => {
    window.cards = new Set()
    const made = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (...asked) { const context = made.apply(this, asked); if (asked[0] === 'webgl2' && context) window.cards.add(context); return context }
  })()`)
  for (let time = 1; time <= 2; time++) {
    await page.click(named('Abrir a cor do trecho 1'))
    await page.until(`window.cards.size === ${time} && document.querySelector('.color-status').textContent === 'Prévia ao vivo'`)
    await page.key('Escape')
    await page.until(`!${panel} && [...window.cards].every(card => card.isContextLost())`)
  }
})

test('a followed window says where the face was not seen, goes there, and comes back in one step', { skip }, async () => {
  await openPanel(masked({ id: 'j', type: 'ellipse', combine: 'add', values: { x: .3, feather: .3 } }))
  await page.until('document.querySelector(".color-window")')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('document.querySelector(".color-part .is-warning")')
  const [{ body }] = await page.evaluate<{ body: { mode: string; itemId: string; startFrame: number; endFrame: number; reframeRegion: { x: number } } }[]>('window.asked.filter(item => item.url.endsWith("/reviews"))')
  assert.deepEqual([body.mode, body.itemId, body.startFrame, body.endFrame, body.reframeRegion.x], ['mask-follow', 'ia', 0, 90, .1])
  await page.click(button('Quadro 20 a 31'))
  assert.equal(await page.evaluate('document.querySelector(".color-time input").value'), '20')
  await page.click(button('Próximo'))
  assert.equal(await page.evaluate('document.querySelector(".color-time input").value'), '60')
  const { parts: [part] } = await savedMask()
  assert.deepEqual([part.id, part.values, part.keys!.x.length, part.unseen!.length], ['j', { feather: .3 }, 2, 1])
  await page.click(button('Desfazer'))
  assert.equal(await page.evaluate(`${named('Mover: Janela redonda')}.getAttribute('aria-valuenow')`), '30')
})

test('a window made while the face was being looked for stays, and the one of the face enters beside it', { skip }, async () => {
  await openPanel(adjust, '&stuck')
  await openMask()
  await page.click(choice('Rosto, seguido sozinho'))
  await page.until('window.asked.some(item => item.url.endsWith("/reviews"))')
  await page.click(choice('Janela redonda'))
  await page.key('Escape')
  await page.evaluate('window.worked = true')
  await page.until('document.querySelectorAll(".color-parts li").length === 2')
  const { parts } = await savedMask()
  assert.equal(new Set(parts.map(({ id }) => id)).size, 2)
  assert.deepEqual(parts.map(({ keys }) => Boolean(keys)), [false, true])
})

test('a reading that waits can be cancelled, and one without an answer says what to do', { skip }, async () => {
  await openPanel(masked({ id: 'j', type: 'ellipse' }), '&stuck')
  await page.until('document.querySelector(".color-window")')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('document.querySelector(".color-running progress")?.value === 40')
  await page.click('document.querySelector(".color-running button")')
  await page.until('window.asked.some(item => item.url === "/jobs/mask-follow/cancel") && !document.querySelector(".color-running")')
  assert.equal(await page.evaluate(undo), true)
  await openPanel(adjust, '&noface')
  await openMask()
  await page.click(choice('Rosto, seguido sozinho'))
  await page.until('document.querySelector(".color-mask .color-bad")?.textContent.includes("mais de um rosto")')
  assert.equal(await page.evaluate(undo), true)
})

test('the layer of a person waits for the cut-out, says so and appears after it', { skip }, async () => {
  await openPanel(masked({ id: 'p', type: 'person' }))
  await page.until('document.querySelector(".color-preview").textContent.includes("falta recortar a pessoa")')
  await page.click(button('Recortar a pessoa'))
  await page.until('!document.querySelector(".color-preview").textContent.includes("falta recortar a pessoa")')
  assert.equal(await page.evaluate(`Boolean(${button('Recortar a pessoa')})`), false)
})

test('a copy warns that the window may fall elsewhere, a .cube does not take it, and the whole sequence offers no mask', { skip }, async () => {
  await openPanel(masked({ id: 'j', type: 'ellipse' }))
  await page.click(button('Copiar e exportar'))
  assert.match(await page.evaluate<string>('document.querySelector(".color-copy .is-warning").textContent'), /pode não cair no rosto/)
  assert.match(await page.evaluate<string>('document.querySelector("[aria-label=\'Exportar a cor\']").textContent'), /não guarda lugar na imagem\. «Correção» tem máscara/)
  assert.equal(await page.evaluate(`Boolean(${button('Exportar .cube')})`), false)
  await page.key('Escape')
  await page.click(button('Abrir a cor da sequência'))
  await page.until(`${panel}?.open`)
  assert.equal(await page.evaluate('document.querySelector(".color-mask")'), null)
})

const lut = (role: string, more: object = {}) => ({ id: 'tabela', type: 'lut', name: 'Filme: azul', options: { table: 'a'.repeat(64), role }, ...more })
const joined = { blend: 'multiply', input: 'base', strength: .5, mask: { parts: [{ id: 'janela', type: 'ellipse' }] } }
const listed = () => page.evaluate('[...document.querySelectorAll(".color-layer > details > summary")].map(item => item.firstChild.textContent.trim())')

test('an imported table that becomes technical loses what a conversion does not take, in one step to undo, and the panel says what', { skip }, async () => {
  await openPanel({ version: 1, mathVersion: 1, layers: [lut('creative', joined)] })
  assert.deepEqual(await listed(), ['Nome, força e mistura', 'Onde esta camada age (Mask)'])
  await page.until(`(() => { const list = document.querySelector('.color-layer > label select'); list.value = 'technical'; list.dispatchEvent(new Event('change', { bubbles: true })); return true })()`)
  assert.deepEqual(await listed(), ['Nome da LUT'])
  assert.match(await page.evaluate<string>('document.querySelector(".color-layer").textContent'), /saíram desta camada: o modo de mistura, «Ler a imagem original», a máscara, a força\. «Desfazer» traz de volta/)
  await page.until('Object.keys(window.asked.filter(item => item.url.includes("/color/table")).at(-1).body.layers[0]).sort().join() === "id,name,options,type"')
  await page.click(button('Desfazer'))
  assert.deepEqual(await listed(), ['Nome, força e mistura', 'Onde esta camada age (Mask)'])
  assert.equal(await page.evaluate(undo), true)
})

test('a refusal names its layer, marks it in the list and takes the person there', { skip }, async () => {
  await openPanel({ version: 1, mathVersion: 1, layers: [lut('technical', { blend: 'multiply' }), ...adjust.layers] })
  await page.until('document.querySelector(".color-refusal")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-refusal p").textContent'), /^«Filme: azul» é uma LUT técnica: converte a imagem toda/)
  assert.equal(await page.evaluate('[...document.querySelectorAll(".color-layers li")].filter(item => item.textContent.includes("recusada")).map(item => item.textContent.includes("Filme: azul")).join()'), 'true')
  await page.click(button('Ir para a camada'))
  assert.deepEqual(await listed(), ['Nome da LUT'])
  await page.click(button('Tirar o modo de mistura'))
  await page.until('!document.querySelector(".color-refusal")')
})

async function mark(at: string) {
  await page.click(at)
  await page.until('document.querySelector(".color-marker img")')
  await page.click(`document.querySelector('.color-mark-pane .color-row button')`)
  await page.click(button('Usar a marca'))
}
const skinAsked = () => page.evaluate<{ body: { skin: object; reference?: object } }[]>('window.asked.filter(item => item.url.endsWith("/color/skin"))')

test('who says that the person is in another shot has to choose it, or say that none is used', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Acertar a pele'))
  await mark(named('Marcar: Pele'))
  assert.equal(await page.evaluate(`${button('Medir e propor')}.disabled`), false)
  await elsewhere()
  assert.equal(await page.evaluate(`${button('Medir e propor')}.disabled`), true)
  await page.click('[...document.querySelectorAll(".color-targets label")].find(item => item.textContent.startsWith("Não usar outro trecho"))')
  await page.click(button('Medir e propor'))
  await answered()
  assert.equal('reference' in (await skinAsked())[0].body, false)
})

test('the same person may be in another project: the skin is marked on its picture, and the request names its version', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Acertar a pele'))
  await mark(named('Marcar: Pele'))
  await elsewhere()
  await pick('Projeto', 'q')
  await pick('Qual trecho está com a pele certa?', 'x')
  await page.until('document.querySelector(".color-still img")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-auto").textContent'), /Pele certa: 1 · Trecho x, de Câmera B/)
  assert.equal(await page.evaluate(`${button('Medir e propor')}.disabled`), true)
  await mark(named('Marcar: Pele, 1 · Trecho x, de Câmera B'))
  await page.click(button('Medir e propor'))
  await answered()
  const [{ body }] = await skinAsked()
  const box = { x: .45, y: .45, width: .1, height: .1 }
  assert.deepEqual([body.skin, body.reference], [{ ...box, frame: 0 }, { projectId: 'q', revisionId: 'q2', segmentId: 'x', skin: { ...box, frame: 60 } }])
  // Back from the answer the choice and its mark are still there.
  await page.click(button('Mudar as marcas'))
  await page.until('document.querySelector(".color-still img")')
  assert.equal(await page.evaluate(`${button('Medir e propor')}.disabled`), false)
})

test('the skin asks where it may change, and following the face comes before the measure', { skip }, async () => {
  await openPanel(adjust)
  await page.click(button('Acertar a pele'))
  await page.click(named('Marcar: Pele'))
  await page.until('document.querySelector(".color-marker img")')
  await page.click(`document.querySelector('.color-mark-pane .color-row button')`)
  await page.click(button('Usar a marca'))
  await page.click('[...document.querySelectorAll(".color-auto input[name=skin-area]")][1]')
  await page.click(button('Medir e propor'))
  await answered()
  const [{ body }] = await page.evaluate<{ body: { person: boolean; face: { type: string; keys: object } } }[]>('window.asked.filter(item => item.url.endsWith("/color/skin"))')
  assert.deepEqual([body.person, body.face.type, Object.keys(body.face.keys)], [false, 'ellipse', ['x']])
})
