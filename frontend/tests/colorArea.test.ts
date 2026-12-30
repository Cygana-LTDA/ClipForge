import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import type { Grade } from '../src/color/sequenceColor.ts'
import type { Operation } from '../src/sequence/base/sequenceAssembly.ts'
import { browser, openPage } from './support/browserPage.ts'

/** The area Cor under real keys and a real mouse (docs/index.html#cor-tela). */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'

const button = (words: string) => `[...document.querySelectorAll('button, summary')].find(item => item.textContent.trim() === ${JSON.stringify(words)} && item.checkVisibility())`
const named = (label: string) => `[...document.querySelectorAll('[aria-label]')].find(item => item.getAttribute('aria-label').startsWith(${JSON.stringify(label)}))`
const slider = (words: string) => `[...document.querySelectorAll('.desk-options label')].find(item => item.textContent.startsWith(${JSON.stringify(words)}) && item.control?.type === 'range' && item.checkVisibility())?.control`
const adjust = { version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { exposure: 1 } }] }
/** The live picture has the colour of now. */
const live = () => page.until('document.querySelector(".color-status")?.textContent === "Prévia ao vivo"')
async function openArea(grade?: object, more = '') {
  await page.open(`?grade=${encodeURIComponent(JSON.stringify(grade ?? null))}${more}`)
  await page.until('document.querySelector(".color-simple") && document.querySelector(".color-preview")')
}
/** One of «Mais controles», by what the person wants to do. */
async function group(title: string) {
  const summary = `[...document.querySelectorAll('.color-group > summary')].find(item => item.textContent.startsWith(${JSON.stringify(title)}))`
  if (!await page.evaluate(`Boolean(document.querySelector('.color-groups'))`)) await page.click(button('Mais controles'))
  if (!await page.evaluate(`${summary}.parentElement.open`)) await page.click(summary)
}
const value = (words: string) => page.evaluate<string>(`${slider(words)}.value`)
/** One step of the keyboard, without the click, which would also move it. */
async function nudge(words: string) {
  await page.until(slider(words))
  await page.evaluate(`${slider(words)}.focus()`)
  await page.key('ArrowUp')
}
const undo = `${button('Desfazer')}.disabled`
/** Each one is a step to undo. */
const saves = () => page.evaluate<Operation[][]>('window.saved')
const saved = (many: number) => page.until(`window.saved.length === ${many}`)
type Layers = { id: string; type: string; name?: string; values?: Record<string, number>; mask?: Mask }[]
const layersOf = (id = 'a') => page.evaluate<Layers>(`window.colourOf(${JSON.stringify(id)})?.layers ?? []`)
const alert = (words: string) => page.until(`[...document.querySelectorAll('[role=alert]')].some(item => item.checkVisibility() && item.textContent.includes(${JSON.stringify(words)}))`)
if (browser) {
  // Here and not in `before`, whose time enters the first test. The area opens once for the same reason: the first time takes the browser twice as long.
  page = await openPage('colorArea.tsx')
  after(() => page.close())
  await openArea()
}

test('the picture follows the hand, letting go saves one step, and «Desfazer» brings the colour back', { skip }, async () => {
  await openArea(adjust)
  await live()
  const { x, y } = await page.middle(slider('Luz'))
  await page.press({ x, y })
  await page.carry({ x: x + 30, y })
  await page.carry({ x: x + 60, y })
  const now = Number(await value('Luz'))
  assert.notEqual(now, 1)
  // The edited video in the middle takes the same table that the area asked for, and nothing was saved yet.
  await page.until('window.held.value?.segmentId === "a" && window.held.value.steps.length > 0')
  assert.equal((await saves()).length, 0)
  await page.letGo()
  await saved(1)
  assert.equal((await layersOf())[0].values!.exposure, now)
  await page.until('window.held.value === null')
  await page.click(button('Desfazer'))
  assert.deepEqual([await value('Luz'), await page.evaluate(undo)], ['1', true])
})

test('while the button is held the video has no colour, and nothing is saved', { skip }, async () => {
  await openArea(adjust)
  await page.press(await page.middle(button('Segure para ver sem a cor')))
  assert.equal(await page.evaluate('window.held.value'), 'bare')
  await page.letGo()
  assert.deepEqual([await page.evaluate('window.held.value'), (await saves()).length], [null, 0])
})


test('Esc in the middle of a drag gives the value back, and the hand that still holds it changes nothing more', { skip }, async () => {
  await openArea(adjust)
  const { x, y } = await page.middle(slider('Luz'))
  await page.press({ x, y })
  await page.carry({ x: x + 70, y })
  assert.notEqual(await value('Luz'), '1')
  await page.key('Escape')
  await page.carry({ x: x + 90, y })
  assert.equal(await value('Luz'), '1')
  await page.letGo()
  await page.settle()
  assert.equal((await saves()).length, 0)
  await nudge('Luz')
  await saved(1)
})

test('choosing another segment, or another area, with the hand on a control saves it where it was made', { skip }, async () => {
  await openArea(adjust, '&busy')
  await nudge('Contraste')
  await page.click(button('Trecho b'))
  assert.equal(await value('Luz'), '0')
  await nudge('Luz')
  await live()
  await page.click(button('Trocar de área'))
  // Another change is on its way, and these go after it.
  assert.equal((await saves()).length, 0)
  await page.evaluate('window.endBusy()')
  await saved(2)
  await page.settle()
  assert.deepEqual((await saves()).map(([step]) => 'segmentId' in step && step.segmentId), ['a', 'b'])
  assert.deepEqual([(await layersOf('a'))[0].values!.exposure, Object.keys((await layersOf('b'))[0].values!)], [1, ['exposure']])
})

test('a segment that is gone takes its colour along, and the area goes to another one', { skip }, async () => {
  await openArea(adjust, '&busy')
  await nudge('Luz')
  await page.click(button('Apagar o trecho a'))
  await page.evaluate('window.endBusy()')
  await page.until('document.querySelector(".color-adjust h3").textContent.includes("Trecho b")')
  assert.deepEqual([(await saves()).length, await page.evaluate('window.held.value')], [0, null])
})

test('a drag in the mesh is one step to undo, also from a point that was not the chosen one', { skip }, async () => {
  await openArea({ version: 1, mathVersion: 1, layers: [{ id: 'malha', type: 'color-warper' }] })
  await group('Mudar só uma cor')
  const middle = await page.middle('document.querySelector(".color-mesh-box")')
  const radius = await page.evaluate<number>('document.querySelector(".color-mesh-box").getBoundingClientRect().width / 2')
  // The fourth ring at 180°: 0.24 of chroma in a drawing that ends at 0.4.
  const at = (degrees: number) => ({ x: middle.x + .6 * radius * Math.cos(degrees * Math.PI / 180), y: middle.y - .6 * radius * Math.sin(degrees * Math.PI / 180) })
  await page.drag([180, 175, 170, 165, 160, 155].map(at))
  const turn = () => page.evaluate<string>(`${named('Quanto o tom muda, em graus')}.value`)
  assert.ok(Math.abs(Number(await turn()) + 25) <= 2, await turn())
  await saved(1)
  await page.key('z', { ctrl: true })
  assert.equal(await turn(), '0')
  assert.equal(await page.evaluate(undo), true)
})

test('Ctrl+Z brings back the point of a curve that Delete took away, and the keyboard stays with the curve', { skip }, async () => {
  await openArea(adjust)
  await group('Curvas de luz')
  await page.click(button('Adicionar ponto'))
  await saved(1)
  await page.drag([await page.middle(named('Ponto 2 de 3'))])
  await page.key('Delete')
  await saved(2)
  assert.equal(await page.evaluate(`${named('Ponto 1 de')} === undefined`), true)
  assert.equal(await page.evaluate('document.querySelector(".color-curves").contains(document.activeElement)'), true)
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
  // One that only the browser touches, and the one of the colour, which writes its number again at each letter.
  await openArea(adjust)
  await stays('document.querySelector("#other")')
  await numbersAreKept(page, ',')
  await stays(named('Luz, valor'))
  // Leaving the field is what saves it: one version, and not one for each digit.
  await saved(1)
  assert.equal((await layersOf())[0].values!.exposure, -.7)
})

test('a comma is the decimal point also in a browser in English, which would swallow it', { skip }, async () => {
  const english = await openPage('colorArea.tsx', { lang: 'en-US' })
  try {
    await english.open(`?grade=${encodeURIComponent(JSON.stringify(adjust))}`)
    // Every number of Edição, and not only the ones of the colour.
    await english.evaluate('document.querySelector("#other").focus()')
    await english.write('1,5')
    assert.equal(await english.evaluate('document.querySelector("#other").value'), '1.5')
    await numbersAreKept(english, '.')
    const field = named('Luz, valor')
    await english.until(field)
    await english.evaluate(`${field}.focus(), ${field}.select()`)
    await english.write('-0,5')
    assert.equal(await english.evaluate(`${field}.value`), '-0.5')
    assert.equal(await english.evaluate(shown(field)), '-0.5')
  } finally { await english.close() }
})

test('the frame of a key is the one that was written, and not the one of each digit on the way', { skip }, async () => {
  const moving = (frames: number[]) => ({ ...adjust, layers: [{ id: 'a', type: 'adjust', keys: { exposure: frames.map((frame, index) => ({ frame, value: index, curve: 'linear' })) } }] })
  await openArea(moving([0, 30, 60]))
  await group('Mudar com o tempo')
  const field = 'document.querySelectorAll(".color-key input")[4]'
  await page.evaluate(`${field}.focus(), ${field}.select()`)
  await page.write('15')
  await page.key('Enter')
  const frames = () => page.evaluate<string[]>('[...document.querySelectorAll(".color-key")].map(item => item.querySelectorAll("input")[0].value + ":" + item.querySelectorAll("input")[1].value)')
  assert.deepEqual(await frames(), ['0:0', '15:2', '30:1'])
  await saved(1)
  // One step to undo, and a frame past the end stops at the last one of the segment.
  await page.click(button('Desfazer'))
  assert.equal(await page.evaluate(undo), true)
  await page.evaluate(`${field}.focus(), ${field}.select()`)
  await page.write('500')
  await page.click(slider('Contraste'))
  assert.equal((await frames())[2], '89:2')
})

test('a click on the drawing makes a point that Delete takes away', { skip }, async () => {
  await openArea(adjust)
  await group('Curvas de luz')
  await page.click('document.querySelector(".color-plot-box")')
  await page.until(`${named('Ponto 2 de 3')} !== undefined`)
  await page.key('Delete')
  assert.equal(await page.evaluate(`${named('Ponto 1 de')} === undefined`), true)
})

type Asked = { url: string; body: { layers: { type: string }[] } }
const tables = () => page.evaluate<Asked[]>('window.asked.filter(item => item.url.includes("/color/table"))').then(asked =>
  asked.map(({ url, body }) => `${body.layers.map(layer => layer.type).join('+')} ${url.split('?')[1]}`))

test('the conversion waits for the person, goes to every segment in one step and is not asked for again', { skip }, async () => {
  await openArea(adjust, '&log')
  await page.until('document.body.textContent.includes("A câmera é Sony.")')
  assert.equal((await tables()).some(item => item.startsWith('log')), false)
  assert.equal(await page.evaluate(`${button('Converter os 3 trechos')}.disabled`), true)
  await page.evaluate(`(() => { const list = document.querySelector('.color-camera'); list.value = 'v-log'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.click(button('Converter os 3 trechos'))
  await saved(1)
  await page.until('window.asked.some(item => item.url.endsWith("frame=0") && item.body?.layers?.[0]?.type === "log")')
  await live()
  const before = (await tables()).filter(item => item.startsWith('log'))
  assert.equal(before.filter(item => item === 'log frame=0').length, 1, before.join())
  await nudge('Luz')
  await saved(2)
  assert.deepEqual((await tables()).filter(item => item.startsWith('log')), before)
  const profiles = (await saves()).map(steps => (steps as Extract<Operation, { op: 'finish-video' }>[]).map(({ segmentId, settings }) => [segmentId, settings!.grade!.layers.map(layer => layer.options?.profile ?? layer.type)]))
  assert.deepEqual(profiles, [[['a', ['v-log', 'adjust']], ['b', ['v-log']], ['c', ['v-log']]], [['a', ['v-log', 'adjust']]]])
})

test('the colour of the whole video goes over the one of the segment, each with its own clock', { skip }, async () => {
  const moving = { ...adjust, layers: [{ id: 'a', type: 'adjust', keys: { exposure: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 80, value: 1, curve: 'linear' }] } }] }
  await openArea(moving)
  await page.click(button('O vídeo inteiro'))
  await nudge('Luz')
  await saved(1)
  await group('Mudar com o tempo')
  await page.click(named('Mudar com o tempo: Luz'))
  await saved(2)
  await page.evaluate('window.clock.go(30)')
  // A second key: with one alone nothing moves, and the frame does not matter. The click puts the control back in the middle, so it takes two steps to differ.
  await page.click(slider('Luz'))
  await page.key('ArrowUp')
  await page.key('ArrowUp')
  await page.until('new Set(window.asked.filter(item => item.url.includes("/color/table?frame=30")).map(item => item.body.layers[0].id)).size === 2')
  assert.deepEqual([...new Set((await saves()).flat().map(operation => operation.op))], ['grade-sequence'])
})

test('while comparing, the colour of the whole video can be left out of the picture, and nothing is saved', { skip }, async () => {
  // It moves, so that each moment asks for a table of it: when it is out of the picture, nobody asks.
  const sequence = { version: 1, mathVersion: 1, layers: [{ id: 'visual', type: 'adjust', keys: { exposure: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 80, value: 1, curve: 'linear' }] } }] }
  await openArea(adjust, `&whole=${encodeURIComponent(JSON.stringify(sequence))}`)
  await live()
  const asked = (frame: number) => `window.asked.some(item => item.url.includes('/color/table?frame=${frame}') && item.body.layers[0].id === 'visual')`
  const both = button('Com a cor do vídeo inteiro')
  await page.click(button('Comparar e medir'))
  await page.click(both)
  await page.evaluate('window.clock.go(30)')
  await page.until('window.asked.some(item => item.url.includes("/color/original?frame=30") || item.url.includes("frame=30"))')
  await page.settle()
  assert.deepEqual(await page.evaluate(`[${both}.getAttribute('aria-pressed'), ${asked(30)}]`), ['false', false])
  await page.click(both)
  await page.until(asked(30))
  assert.equal((await saves()).length, 0)
})

test('a copy is one step, and a segment that stopped taking it is not sent', { skip }, async () => {
  await openArea(adjust)
  await group('Igualar e copiar')
  for (const index of [1, 2]) await page.click(`document.querySelectorAll('.color-copy input')[${index}]`)
  // An animation of 60 frames fits in the second segment and not in the third, which has 10.
  await group('Mudar com o tempo')
  await page.click(named('Mudar com o tempo: Luz'))
  await page.evaluate('window.clock.go(40)')
  await nudge('Luz')
  await page.click(button('Copiar para 1 trecho'))
  await page.until('document.querySelector(".color-copy").textContent.includes("Cor copiada para 1 trecho.")')
  assert.deepEqual((await saves()).at(-1)!.map(operation => 'segmentId' in operation && operation.segmentId), ['b'])
})

test('an adjustment takes a name as it is written, and its block stays open', { skip }, async () => {
  await openArea(adjust)
  await group('Tudo o que está aplicado')
  await page.click('document.querySelector(".color-layers li button")')
  await page.click(button('Nome, força e jeito de juntar'))
  await page.click('document.querySelector(".color-blend input")')
  await page.key('a', { ctrl: true })
  await page.type('Céu mais frio')
  await page.key('Enter')
  assert.equal(await page.evaluate('document.querySelector(".color-layers li button").firstChild.textContent'), 'Céu mais frio')
  assert.equal(await page.evaluate('document.querySelector(".color-blend").open'), true)
  await saved(1)
})

test('the numbers of the wheels are seen whole', { skip }, async () => {
  await openArea({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { liftRed: -.0371, liftGreen: -.1234, liftBlue: -.2222, lift: -.1111 } }] })
  await group('Tingir escuro')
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
const match = async () => { await group('Igualar e copiar'); await page.click(button('Igualar a cor de outro trecho')) }
const answered = () => page.until('document.querySelector(".color-answer")')

test('a proposal changes nothing until it is accepted, and is one step to undo in every segment', { skip }, async () => {
  await openArea(adjust)
  await page.click(button('Corrigir sozinho'))
  await page.click('[...document.querySelectorAll(".color-targets label")].find(item => item.textContent === "Todos")')
  await page.click(button('Medir e propor'))
  await answered()
  assert.deepEqual((await measured()).map(({ body }) => body.segments.map(({ segmentId, grade }) => [segmentId, grade.layers.length]).flat()), [['a', 1], ['b', 0], ['c', 0]])
  assert.match(await page.evaluate<string>('document.querySelector(".color-answer").textContent'), /A imagem está quente\. Confiança média \(50%\).*Nota de proposed\./)
  // The two colours side by side, over the video.
  await page.until('document.querySelector(".color-preview").checkVisibility() && document.querySelector(".color-side.is-after").textContent === "Com a proposta"')
  assert.equal((await saves()).length, 0)
  await page.click(button('Aceitar em 3 trechos'))
  await saved(1)
  const ids = async () => Promise.all(['a', 'b', 'c'].map(async id => (await layersOf(id)).map(layer => layer.id).join()))
  assert.deepEqual([await ids(), (await layersOf())[0].name], [['auto,correcao', 'auto', 'auto'], 'Correção automática'])
  await page.click(button('Desfazer'))
  assert.deepEqual([await ids(), await page.evaluate(undo)], [['correcao', '', ''], true])
})

test('a number changed in the proposal is the one that is accepted, and what is thrown away leaves nothing', { skip }, async () => {
  await openArea(adjust)
  await page.click(button('Corrigir sozinho'))
  await page.click(button('Medir e propor'))
  await answered()
  await nudge('Quente ou frio')
  await page.until('document.querySelector(".color-answer").textContent.includes("a proposta era")')
  const chosen = await value('Quente ou frio')
  await page.click(button('Aceitar'))
  await saved(1)
  assert.equal((await layersOf())[0].values!.temperature, Number(chosen))
  await page.click(button('Corrigir sozinho'))
  await page.click(button('Medir e propor'))
  await answered()
  await page.click(button('Descartar'))
  assert.deepEqual([(await saves()).length, await page.evaluate('document.querySelector(".color-auto")')], [1, null])
})

test('cancelling a reading, by the button or by Esc, ends the request and leaves the marks as they were', { skip }, async () => {
  await openArea(adjust, '&auto=slow')
  await page.click(button('Corrigir sozinho'))
  for (const [index, stop] of [() => page.click('document.querySelector(".color-running button")'), () => page.key('Escape')].entries()) {
    await page.click(button('Medir e propor'))
    await page.until('document.querySelector(".color-running progress")')
    await stop()
    await page.until(`window.stopped === ${index + 1} && ${button('Medir e propor')}`)
  }
  assert.deepEqual(await page.evaluate(`[Boolean(${button('Voltar aos ajustes')}), document.querySelector('.color-answer')]`), [true, null])
})

test('a proposal that was not accepted is not left behind without a question', { skip }, async () => {
  const title = () => page.evaluate<string>('document.querySelector(".color-adjust h3").textContent')
  await openArea(adjust)
  for (const [index, way] of ['Descartar e ir', 'Aceitar e ir'].entries()) {
    await page.click(button('Trecho a'))
    await page.click(button('Corrigir sozinho'))
    await page.click(button('Medir e propor'))
    await answered()
    await page.click(button('Trecho b'))
    await alert('Você ainda está no trecho 1')
    assert.match(await title(), /^Trecho 1/)
    await page.evaluate('window.leave()')
    assert.deepEqual(await page.evaluate('[window.questions, location.search.includes("left")]'), [index + 1, false])
    await page.click(button(way))
    await page.until('document.querySelector(".color-adjust h3").textContent.startsWith("Trecho 2")')
    assert.equal((await saves()).length, index, way)
  }
})

test('leaving the project while a face is being followed asks first', { skip }, async () => {
  await openMasked([{ id: 'j', type: 'ellipse' }], '&stuck')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('window.asked.some(item => item.url.endsWith("/reviews"))')
  await page.evaluate('window.leave()')
  assert.equal(await page.evaluate('window.questions'), 1)
})

test('the marks of a match are made with the keyboard, on the two segments, and go in the request', { skip }, async () => {
  await openArea(adjust)
  await match()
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
  await openArea(adjust, '&still=120')
  await match()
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
  await openArea(adjust)
  await match()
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
  await saved(1)
  assert.equal((await layersOf()).length, 2)
  assert.deepEqual(await page.evaluate('window.asked.filter(item => item.url.startsWith("/projects/q/") && item.body && !item.url.includes("/color/frame"))'), [])
})

test('a recording of another project that is not converted is said before anything is marked, and an empty project says so', { skip }, async () => {
  await openArea(adjust, '&hdr')
  await match()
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
  await openArea(adjust, '&wide')
  await match()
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
  await openArea(adjust)
  await page.click(button('Corrigir sozinho'))
  await page.click(named('Marcar: Pele'))
  await page.until('document.querySelector(".color-marker img")')
  await page.key('Escape')
  await page.until(`!document.querySelector('.color-marker') && document.activeElement === ${named('Marcar: Pele')}`)
  assert.equal(await page.evaluate(`Boolean(${button('Medir e propor')})`), true)
})

test('a recording that needs to be converted is converted, which is one step, and measured again', { skip }, async () => {
  await openArea(adjust, '&auto=convert')
  await page.click(button('Corrigir sozinho'))
  await page.click(button('Medir e propor'))
  await page.click(button('Converter e medir de novo'))
  await page.until('document.querySelector(".color-reasons")')
  assert.deepEqual((await measured()).map(({ body }) => body.segments[0].grade.layers.length), [1, 2])
  assert.equal((await layersOf()).length, 2)
  await page.click(button('Aceitar'))
  await saved(2)
  assert.equal((await layersOf()).length, 3)
})

for (const [status, words, more] of [['nothing', 'Nada a mudar', 'Fechar'], ['not-comparable', 'Não dá para comparar', 'Marcar nos dois trechos'], ['failed', 'Não deu para medir', 'Medir de novo']]) {
  test(`the answer «${status}» says what it is and always shows its notes`, { skip }, async () => {
    await openArea(adjust, `&auto=${status}`)
    await page.click(button('Corrigir sozinho'))
    await page.click(button('Medir e propor'))
    await answered()
    const text = await page.evaluate<string>('document.querySelector(".color-answer").textContent')
    assert.ok(text.includes(words) && text.includes(`Nota de ${status}.`), text)
    assert.equal(await page.evaluate(`Boolean(${button(more)}) && !${button('Aceitar')}`), true, status)
  })
}

test('a recording that may be Log is said to be so, and the way to the camera is one click', { skip }, async () => {
  await openArea(adjust, '&auto=log&log')
  await page.click(button('Corrigir sozinho'))
  await page.click(button('Medir e propor'))
  await answered()
  await page.click(button('Escolher a câmera'))
  await page.until('document.activeElement?.tagName === "SELECT" && document.activeElement.className === "color-camera"')
  assert.equal((await saves()).length, 0)
})

// ---- Halation and grain ----

const effect = (words: string) => `[...document.querySelectorAll('.color-effect label')].find(item => item.textContent.startsWith(${JSON.stringify(words)}))`
const openEffects = () => group('Acabamento de filme')

test('halation and grain say that the live preview leaves them out and what the grain costs, and are saved without a layer', { skip }, async () => {
  await openArea()
  await openEffects()
  await page.click(effect('Halo'))
  await page.until('document.querySelector(".color-missing")?.textContent.includes("não mostra o halo.")')
  await page.click(effect('Grão'))
  await page.until('document.querySelector(".color-missing").textContent.includes("o halo nem o grão") && document.querySelector(".color-warning").textContent.includes("O arquivo cresce.")')
  await nudge('Força do halo')
  await saved(3)
  const grade = await page.evaluate<Grade>('window.colourOf("a")')
  assert.deepEqual([grade.layers, Object.keys(grade.halation!.values!), grade.grain], [[], ['strength'], { enabled: true }])
})

test('the frame of the finished video is asked for with both colours, and the live preview comes back', { skip }, async () => {
  await openArea({ ...adjust, halation: { enabled: true } })
  await page.click(button('Comparar e medir'))
  await page.until(button('Ver como sai no vídeo'))
  await page.click(button('Ver como sai no vídeo'))
  await page.until('document.querySelector(".color-finished img")')
  const [final] = await page.evaluate<{ url: string; body: { segment: { halation: object }; sequence: null } }[]>('window.asked.filter(item => item.url.includes("final=true"))')
  assert.deepEqual([final.url.includes('clock='), Boolean(final.body.segment.halation), final.body.sequence], [false, true, null])
  await page.click(button('Voltar à prévia ao vivo'))
  assert.equal(await page.evaluate('document.querySelector(".color-finished")'), null)
})

test('with grain in the whole video, a segment takes it, has its own or refuses it', { skip }, async () => {
  const whole = { version: 1, mathVersion: 1, layers: [], grain: { enabled: true } }
  await openArea(undefined, `&whole=${encodeURIComponent(JSON.stringify(whole))}`)
  await page.until('document.querySelector(".color-missing")?.textContent.includes("o grão")')
  await openEffects()
  assert.equal(await page.evaluate(`${effect('O mesmo do vídeo inteiro')}.control.checked`), true)
  await page.click(effect('Este trecho sempre sem grão'))
  await page.until('!document.querySelector(".color-missing")')
  await saved(1)
  assert.deepEqual(await page.evaluate('window.colourOf("a").grain'), { enabled: false })
})

test('a refusal because of the halation says what to do in the words of the screen', { skip }, async () => {
  await openArea({ ...adjust, layers: [...adjust.layers, { id: 'x', type: 'adjust', name: 'Por cima', input: 'base', values: { tint: 4 } }] })
  await openEffects()
  await page.click(effect('Halo'))
  await page.until('document.querySelector(".color-refusal")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-refusal").textContent'), /«Por cima» não pode partir da imagem original/)
  // What the server refuses is not saved, and Ctrl+Z gives up only it.
  assert.equal((await saves()).length, 0)
  await page.key('z', { ctrl: true })
  await page.until(`!document.querySelector(".color-refusal") && !${effect('Halo')}.control.checked`)
  await page.click(effect('Halo'))
  await page.click(button('Desligar o halo'))
  await page.until('!document.querySelector(".color-refusal")')
  await page.settle()
  assert.equal((await saves()).length, 0)
})

// ---- Masks ----

type Mask = { parts: { id: string; type: string; combine?: string; values?: Record<string, number>; keys?: Record<string, { frame: number; value: number }[]>; points?: object[]; unseen?: object[] }[]; invert?: boolean }
const masked = (...parts: object[]) => ({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { exposure: 1 }, mask: { parts } }] })
const choice = (words: string) => `[...document.querySelectorAll('.color-mask li button')].find(item => item.textContent.startsWith(${JSON.stringify(words)}) && item.checkVisibility())`
const openMask = () => group('Só uma parte')
/** An adjustment that is only for a part of the picture, chosen in the list. */
async function openMasked(parts: object[], more = '') {
  await openArea(masked(...parts), more)
  await group('Tudo o que está aplicado')
  await page.click('document.querySelector(".color-layers li button")')
  await openMask()
}
const savedMask = async (): Promise<Mask> => { await live(); await page.settle(); return (await layersOf()).at(-1)!.mask! }
const inPicture = async (places: [number, number][]) => {
  const box = await page.evaluate<{ x: number; y: number; width: number; height: number }>('document.querySelector(".color-picture").getBoundingClientRect().toJSON()')
  return places.map(([x, y]) => ({ x: box.x + x * box.width, y: box.y + y * box.height }))
}
const close = (actual: number | undefined, wanted: number) => assert.ok(Math.abs(actual! - wanted) < .02, `${actual} e não ${wanted}`)

test('a window is drawn over the picture, moves with the mouse and the arrows, and each of these is one step to undo', { skip }, async () => {
  await openArea(adjust)
  await openMask()
  await page.click(choice('Janela redonda'))
  await page.until('document.querySelector(".color-window[data-drawing]")')
  await page.drag(await inPicture([[.2, .2], [.3, .4], [.5, .6]]))
  await page.until('!document.querySelector(".color-window[data-drawing]")')
  // By the inside of the window, away from every handle.
  await page.drag(await inPicture([[.3, .35], [.4, .4], [.45, .4]]))
  await page.key('ArrowRight', { shift: true })
  await saved(4)
  const { parts: [part] } = await savedMask()
  // It is an adjustment of its own, and the one of the whole picture stays as it was.
  assert.deepEqual((await layersOf()).map(({ id, name, mask }) => [id === 'correcao', name, Boolean(mask)]), [[true, undefined, false], [false, 'Janela redonda', true]])
  for (const [name, wanted] of Object.entries({ x: .55, y: .45, width: .3, height: .4 })) close(part.values![name] ?? .4, wanted) // .4 is the size of the contract, which is not written.
  for (const x of [.5, .35]) {
    await page.click(button('Desfazer'))
    close(await page.evaluate<number>(`${named('Mover: Janela redonda')}.getAttribute('aria-valuenow') / 100`), x)
  }
})

test('the parts are joined, turned over and taken away, and what they take is seen in black and white', { skip }, async () => {
  await openMasked([{ id: 'j', type: 'ellipse' }])
  await page.click(button('Juntar outra parte'))
  await page.click(choice('Janela de pontos'))
  await page.key('Escape')
  await page.evaluate(`(() => { const list = document.querySelector('.color-part select'); list.value = 'subtract'; list.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.click(button('Mais um ponto'))
  await page.click(named('Ponto 1 de 5'))
  await page.key('Delete')
  await page.click(`document.querySelector('.color-mask > .assembly-check input')`)
  await page.click(button('Ver a parte escolhida'))
  await page.until('document.querySelector(".color-mask-picture p")?.textContent.startsWith("Branco:")')
  const mask = await savedMask()
  assert.deepEqual([mask.invert, mask.parts.map(({ type, combine, points }) => [type, combine, points?.length])], [true, [['ellipse', undefined, undefined], ['polygon', 'subtract', 4]]])
  await page.click(named('Tirar a parte: Janela redonda'))
  assert.equal(await page.evaluate('document.querySelectorAll(".color-parts li").length'), 1)
  await page.click(button('Valer na imagem inteira'))
  assert.equal(await page.evaluate('document.querySelector(".color-window, .color-mask-picture")'), null)
})

test('the dropper of a range reads the picture and puts the colour that was pointed at', { skip }, async () => {
  await openArea(adjust)
  await openMask()
  await page.click(choice('Faixa de cor'))
  await page.until('document.querySelector(".color-picture[data-dropping] .drag-handle")')
  await page.click(button('Usar o ponto marcado'))
  await page.until('document.querySelector(".color-part .color-white p").textContent.startsWith("Pronto")')
  assert.deepEqual((await savedMask()).parts, [{ id: 'faixa-de-cor', type: 'range', values: { hueStart: 100, hueEnd: 140 } }])
})

test('a dropper that was given up changes nothing when its answer arrives', { skip }, async () => {
  await openArea(adjust, '&picking')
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

test('in motion the preview says what it leaves out, and a dropper waits for the still picture', { skip }, async () => {
  await openArea({ ...adjust, halation: { enabled: true } }, '&video')
  await page.click(button('Comparar e medir'))
  await page.until('document.querySelector(".color-missing")')
  await page.click(button('Ver este trecho em movimento'))
  await page.until(`${button('Pausar')} && document.querySelector('.color-status').textContent === 'Em movimento'`)
  assert.match(await page.evaluate<string>('document.querySelector(".color-missing")?.textContent ?? ""'), /Em movimento, .* não mostra o halo/)
  await group('Luz e branco')
  await page.click(button('Apontar o branco na imagem'))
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
  await openArea(adjust, '&stuck')
  await page.click(button('Comparar e medir'))
  const asked = (end: string) => `window.asked.filter(({ url }) => url.endsWith(${JSON.stringify(end)})).length`
  for (let time = 1; time <= 2; time++) {
    await page.click(button('Ver este trecho em movimento'))
    await page.until(`${button('Cancelar o preparo')} && ${asked('/reviews')} === ${time}`)
    await page.click(button('Cancelar o preparo'))
    await page.until(`${asked('/jobs/color-source/cancel')} === ${time}`)
    assert.equal(await page.evaluate(`Boolean(${button('Cancelar o preparo')})`), false)
  }
  assert.equal(await page.evaluate(`${button('Ver este trecho em movimento')}.disabled`), false)
})

test('a server that does not take the cancelling is said, by the light video and by the cutting out of a person', { skip }, async () => {
  const words = 'Não deu para cancelar, e o trabalho continua no computador até terminar. Motivo: O banco está ocupado.'
  await openArea(adjust, '&stuck&deaf')
  await page.click(button('Comparar e medir'))
  await page.click(button('Ver este trecho em movimento'))
  await page.click(button('Cancelar o preparo'))
  await page.until(`document.querySelector(".color-preview").textContent.includes(${JSON.stringify(words)})`)
  await openMasked([{ id: 'p', type: 'person' }], '&stuck&deaf')
  await page.click(button('Recortar a pessoa'))
  await page.until('document.querySelector(".color-running button")')
  await page.click('document.querySelector(".color-running button")')
  await page.until(`document.querySelector(".color-bad")?.textContent === ${JSON.stringify(words)}`)
})

test('the border of a range of colour is also said to be approximate', { skip }, async () => {
  await openMasked([{ id: 'f', type: 'range', values: { hueStart: 20, hueEnd: 80 } }])
  await live()
  assert.match(await page.evaluate<string>('document.querySelector(".color-missing")?.textContent ?? ""'), /A borda da parte escolhida é aproximada/)
})

test('in a narrow window the controls that are always in sight still have room', { skip }, async () => {
  await openArea()
  try {
    for (const width of [400, 640]) {
      await page.resize({ width, height: 800 })
      const wide = await page.evaluate<number>(`${slider('Luz')}.getBoundingClientRect().width`)
      assert.ok(wide >= 150, `${width}: ${wide}`)
    }
  } finally { await page.resize() }
})

test('leaving the area, or the project, gives the graphics card back, and coming back shows the picture at once and asks for nothing', { skip }, async () => {
  await page.open('?styles')
  await page.evaluate(`(() => {
    window.cards = new Set()
    const made = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (...asked) { const context = made.apply(this, asked); if (asked[0] === 'webgl2' && context) window.cards.add(context); return context }
  })()`)
  // The live picture and the cards of the styles: one each, whatever the number of cards.
  await nudge('Luz')
  await page.until('document.querySelectorAll(".color-style[data-state=ready]").length === 3')
  await live()
  const tables = 'window.asked.filter(item => item.url.includes("/color/table")).length'
  const asked = await page.evaluate<number>(tables)
  await page.click(button('Trocar de área'))
  const lost = (size: number) => page.until(`window.cards.size === ${size} && [...window.cards].every(card => card.isContextLost())`)
  // Of the live picture only the next ones are counted: the first is from before the page was watched.
  await lost(1)
  // The size is of the picture of the recording: an empty canvas has another one.
  assert.equal(await page.evaluate(`(async () => { ${button('Trocar de área')}.click(); await Promise.resolve(); return document.querySelector('.color-preview canvas').width })()`), 64)
  await live()
  // The cards wait for the hand to rest before they ask for anything.
  await page.evaluate('new Promise(done => setTimeout(done, 350))')
  assert.deepEqual([await page.evaluate(tables), await page.evaluate('document.querySelectorAll(".color-style[data-state=ready]").length')], [asked, 3])
  await page.click(button('Trocar de área'))
  await lost(2)
  await page.click(button('Trocar de área'))
  await live()
  await page.evaluate('window.unmount()')
  await lost(3)
})

test('a followed window says where the face was not seen, goes there, and comes back in one step', { skip }, async () => {
  await openMasked([{ id: 'j', type: 'ellipse', combine: 'add', values: { x: .3, feather: .3 } }])
  await page.until('document.querySelector(".color-window")')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('document.querySelector(".color-part .is-warning")')
  const [{ body }] = await page.evaluate<{ body: { mode: string; itemId: string; startFrame: number; endFrame: number; reframeRegion: { x: number } } }[]>('window.asked.filter(item => item.url.endsWith("/reviews"))')
  assert.deepEqual([body.mode, body.itemId, body.startFrame, body.endFrame, body.reframeRegion.x], ['mask-follow', 'ia', 0, 90, .1])
  assert.match(await page.evaluate('document.querySelector(".color-part [role=status].is-warning").textContent'), /^Confira a janela no vídeo/)
  await page.click(button('Ir para 0:00,7 a 0:01,1'))
  assert.equal(await page.evaluate('window.clock.at'), 20)
  await page.click(button('Próximo'))
  assert.equal(await page.evaluate('window.clock.at'), 60)
  const { parts: [part] } = await savedMask()
  assert.deepEqual([part.id, part.values, part.keys!.x.length, part.unseen!.length], ['j', { feather: .3 }, 2, 1])
  await page.click(button('Desfazer'))
  assert.equal(await page.evaluate(`${named('Mover: Janela redonda')}.getAttribute('aria-valuenow')`), '30')
})

test('a window made while the face was being looked for stays, and the one of the face enters beside it', { skip }, async () => {
  await openArea(adjust, '&stuck')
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
  await openMasked([{ id: 'j', type: 'ellipse' }], '&stuck')
  await page.until('document.querySelector(".color-window")')
  await page.click(button('Seguir o rosto desta janela'))
  await page.until('document.querySelector(".color-running progress")?.value === 40')
  await page.click('document.querySelector(".color-running button")')
  await page.until('window.asked.some(item => item.url === "/jobs/mask-follow/cancel") && !document.querySelector(".color-running")')
  assert.equal((await saves()).length, 0)
  await openArea(adjust, '&noface')
  await openMask()
  await page.click(choice('Rosto, seguido sozinho'))
  await page.until('document.querySelector(".color-mask .color-bad")?.textContent.includes("mais de um rosto")')
  assert.equal((await saves()).length, 0)
})

test('the part of a picture is asked of the segment of its colour, also when the person already went to another one', { skip }, async () => {
  await openArea(masked({ id: 'p', type: 'person' }), '&slow')
  await page.until('window.endTable')
  await page.evaluate(`${button('Trecho b')}.click()`)
  await page.evaluate('window.endTable()')
  const asked = 'window.asked.filter(({ url }) => url.includes("/color/mask")).map(({ url }) => url.split("/segments/")[1][0])'
  await page.until(`${asked}.length`)
  assert.deepEqual(await page.evaluate(`[...new Set(${asked})]`), ['a'])
})

test('the adjustment of a person waits for the cut-out, says so and appears after it', { skip }, async () => {
  await openMasked([{ id: 'p', type: 'person' }])
  await page.until('document.querySelector(".color-preview").textContent.includes("falta recortar a pessoa")')
  const steps = 'window.edited.steps({ segmentId: "a", clock: 0, finish: { grade: window.colourOf("a") } }, undefined, 0, false)'
  await page.until(`${steps}.length > 0`)
  await page.click(button('Recortar a pessoa'))
  await page.until('!document.querySelector(".color-preview").textContent.includes("falta recortar a pessoa")')
  assert.equal(await page.evaluate(`Boolean(${button('Recortar a pessoa')})`), false)
  // The edited video hears of it, and asks again for the colours that it made without the person.
  assert.equal(await page.evaluate('window.held.cuts'), 1)
  assert.equal(await page.evaluate(`${steps}.some(({ mask }) => mask)`), false)
  await page.evaluate('window.edited.retry()')
  await page.until(`${steps}.some(({ mask }) => mask)`)
})

test('a copy warns that the window may fall elsewhere, a .cube does not take it, and the whole video offers no part of the picture', { skip }, async () => {
  await openArea(masked({ id: 'j', type: 'ellipse' }))
  await group('Igualar e copiar')
  assert.match(await page.evaluate<string>('document.querySelector(".color-copy .is-warning").textContent'), /pode não cair no rosto/)
  await group('Levar para outro programa')
  assert.match(await page.evaluate<string>('document.querySelector(".color-groups").textContent'), /não guarda lugar na imagem\. «Correção» vale só numa parte/)
  assert.equal(await page.evaluate(`Boolean(${button('Exportar .cube')})`), false)
  await page.click(button('O vídeo inteiro'))
  assert.equal(await page.evaluate('[...document.querySelectorAll(".color-group > summary")].some(item => /Só uma parte|Converter|Igualar/.test(item.textContent))'), false)
})

const lut = (role: string, more: object = {}) => ({ id: 'tabela', type: 'lut', name: 'Filme: azul', options: { table: 'a'.repeat(64), role }, ...more })
const joined = { blend: 'multiply', input: 'base', strength: .5, mask: { parts: [{ id: 'janela', type: 'ellipse' }] } }
const listed = () => page.evaluate('[...document.querySelectorAll(".color-layer > details > summary")].map(item => item.firstChild.textContent.trim())')

test('an imported table that becomes technical loses what a conversion does not take, in one step to undo, and the screen says what', { skip }, async () => {
  await openArea({ version: 1, mathVersion: 1, layers: [lut('creative', joined)] })
  await group('Tudo o que está aplicado')
  await page.click('document.querySelector(".color-layers li button")')
  assert.deepEqual(await listed(), ['Nome, força e jeito de juntar'])
  await page.until(`(() => { const list = document.querySelector('.color-layer > label select'); list.value = 'technical'; list.dispatchEvent(new Event('change', { bubbles: true })); return true })()`)
  assert.deepEqual(await listed(), ['Nome do arquivo'])
  assert.match(await page.evaluate<string>('document.querySelector(".color-layer").textContent'), /saíram daqui: o jeito de juntar, «Partir da imagem original», a parte escolhida da imagem, a força\. «Desfazer» traz de volta/)
  await saved(1)
  assert.deepEqual(Object.keys((await layersOf())[0]).sort(), ['id', 'name', 'options', 'type'])
  await page.click(button('Desfazer'))
  assert.deepEqual(await listed(), ['Nome, força e jeito de juntar'])
  assert.equal(await page.evaluate(undo), true)
})

test('a refusal names its adjustment, marks it in the list and takes the person there', { skip }, async () => {
  await openArea({ version: 1, mathVersion: 1, layers: [lut('technical', { blend: 'multiply' }), ...adjust.layers] })
  await page.until('document.querySelector(".color-refusal")')
  assert.match(await page.evaluate<string>('document.querySelector(".color-refusal p").textContent'), /^«Filme: azul» é um arquivo que converte a gravação/)
  await page.click(button('Ver esse ajuste'))
  assert.equal(await page.evaluate('[...document.querySelectorAll(".color-layers li")].filter(item => item.textContent.includes("recusado")).map(item => item.textContent.includes("Filme: azul")).join()'), 'true')
  assert.deepEqual(await listed(), ['Nome do arquivo'])
  await page.click(button('Tirar o jeito de juntar'))
  await page.until('!document.querySelector(".color-refusal")')
  await saved(1)
})

async function mark(at: string) {
  await page.click(at)
  await page.until('document.querySelector(".color-marker img")')
  await page.click(`document.querySelector('.color-mark-pane .color-row button')`)
  await page.click(button('Usar a marca'))
}
const skin = async () => { await group('Cor da pele'); await page.click(button('Acertar a pele')) }
const skinAsked = () => page.evaluate<{ body: { skin: object; reference?: object } }[]>('window.asked.filter(item => item.url.endsWith("/color/skin"))')

test('who says that the person is in another shot has to choose it, or say that none is used', { skip }, async () => {
  await openArea(adjust)
  await skin()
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
  await openArea(adjust)
  await skin()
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
  await openArea(adjust)
  await skin()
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

// ---- The styles ----

const card = (id: string) => `document.querySelector('[data-style="${id}"]')`

test('a style is one click, another one takes its place, and «Sem estilo» takes only it away', { skip }, async () => {
  await openArea(adjust, '&styles&kept')
  const now = async () => (await layersOf()).map(({ type, name }) => name ?? type).join()
  await page.until(card('meu'))
  for (const [index, [id, wanted]] of [['cinematic', 'adjust,cinematic'], ['sepia', 'adjust,sepia'], ['meu', 'adjust,Frio'], ['none', 'adjust']].entries()) {
    await page.click(card(id))
    await saved(index + 1)
    assert.deepEqual([await now(), await page.evaluate(`${card(id)}.getAttribute('aria-pressed')`)], [wanted, 'true'], id)
  }
  // The one whose file is not on this machine says so, and cannot be put on.
  assert.deepEqual(await page.evaluate(`[${card('sem')}.disabled, ${card('sem')}.textContent.includes('Falta neste computador')]`), [true, true])
})

test('cards without the picture of the recording say so, and «Tentar de novo» brings them', { skip }, async () => {
  await openArea(undefined, '&styles&nopicture')
  await alert('3 estilos ficaram sem o quadro')
  await page.evaluate('window.opens = true')
  await page.click(`[...document.querySelectorAll(".color-styles button")].find(item => item.textContent === "Tentar de novo")`)
  await page.until('document.querySelectorAll(".color-style[data-state=ready]").length === 3 && !document.querySelector(".color-styles [role=alert]")')
})

test('the cards ask for few things at a time, and give up what nobody waits for any more', { skip }, async () => {
  const ready = 'document.querySelectorAll(".color-style[data-state=ready]").length === 3'
  const drawn = () => page.evaluate<number>('window.asked.filter(item => item.url.includes("/color/frame") && item.body).length')
  // The server draws the card of a colour with the halation alone: of the grain it would draw nothing.
  await openArea({ ...adjust, halation: { enabled: false }, grain: { enabled: true, values: { amount: 25 } } }, '&styles')
  await page.until(ready)
  assert.equal(await drawn(), 0)
  await openArea({ ...adjust, halation: { enabled: true, values: { strength: 35 } } }, '&styles')
  await page.until(ready)
  assert.equal(await drawn(), 3)
  // As the edited video writes the same colour, whoever wrote it: one table serves both.
  await openArea({ ...adjust, layers: [{ enabled: true, strength: 1, ...adjust.layers[0] }] })
  await live()
  assert.deepEqual(await page.evaluate('window.asked.find(item => item.url.includes("/color/table")).body.layers'), adjust.layers)
  await openArea(undefined, '&styles&slow&kept')
  const waiting = () => page.evaluate<number>('window.asked.filter(item => item.url.includes("/color/table") && item.body.layers.length).length - window.stopped')
  await page.until('window.asked.filter(item => item.url.includes("/color/table") && item.body.layers.length).length === 2')
  await page.settle()
  assert.equal(await waiting(), 2)
  await page.evaluate('window.clock.plays = true; window.clock.go(1)')
  await page.until('window.stopped === 2')
  assert.equal(await waiting(), 0)
})
