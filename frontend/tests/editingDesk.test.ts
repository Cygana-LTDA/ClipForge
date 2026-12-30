import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'
import { recordingAt } from './support/recording.ts'

/** The editing screen with a version open: one screen, an item that opens its options, and changes that wait until they are saved. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
const open = async (rest = '', ready = '.timeline-item') => { await page.open(`?n=${++opened}${rest}`); await page.until(`document.querySelector(${JSON.stringify(ready)})`) }
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
  await open()
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`)
const tool = (id: string, inside = '') => page.click(`document.querySelector(${JSON.stringify(`${inside} [data-tool="${id}"]`)})`)
/** The form that takes the exact time: it is on the shelf, and the bar does the same at once. */
const exact = async (id: string) => {
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await tool(id, '.desk-shelf')
}
/** The line of the timeline at a frame, as the hand on the ruler leaves it. */
const recordingLine = (frame: number) => `(() => { const line = document.querySelector('.timeline-ruler input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(line, ${frame}); line.dispatchEvent(new Event('input', { bubbles: true })) })()`
const items = () => page.evaluate<number>('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item").length')

test('the screen fits the window in every area, and only its columns scroll', { skip }, async () => {
  await open('&colour#editing-color', '.color-more')
  // The area Cor with everything open: over the video, at the end of its bar and in its column.
  const button = (words: string) => `[...document.querySelectorAll('.stage-tools button, .color-more')].find(item => item.textContent.startsWith(${JSON.stringify(words)}))`
  await page.click(button('Mais controles'))
  await page.click(button('Comparar'))
  await page.until('document.querySelector(".color-scopes")')
  for (const [width, height] of [[1600, 900], [1440, 810], [1366, 768], [1280, 720]]) {
    await page.resize({ width, height })
    for (const anchor of ['editing-sequence', 'editing-color', 'editing-review', 'editing-renders', 'editing-cut']) {
      await page.evaluate(`location.hash = ${JSON.stringify(anchor)}`)
      await page.settle()
      const size = await page.evaluate<{ page: number[]; out: string[] }>(`({ page: [document.documentElement.scrollHeight, document.documentElement.scrollWidth],
        out: [...document.querySelectorAll('.desk > :not([hidden])')].filter(region => { const box = region.getBoundingClientRect(); return box.right > innerWidth + 1 || box.bottom > innerHeight + 1 || region.scrollWidth > region.clientWidth + 1 }).map(region => region.className) })`)
      assert.deepEqual(size, { page: [height, width], out: [] }, `${width}×${height}, ${anchor}`)
      // The note about the exact preview gives its room to the buttons of the area, and is not written over them.
      if (anchor === 'editing-color') assert.ok(await page.evaluate('document.querySelector(".stage-notices summary").getBoundingClientRect().right <= document.querySelector(".stage-tools").getBoundingClientRect().left'), `${width}×${height}`)
    }
  }
  await page.resize()
})

test('a colour in the hand goes before the cut, which gets it on both halves, and the arrows with Alt carry the piece also from a slider', { skip }, async () => {
  await open('&colour#editing-color', '.color-simple')
  const light = '[...document.querySelectorAll(".color-simple input[type=range]")][0]'
  const ops = () => page.evaluate<string>('window.asked.filter(({ url }) => url === "apply").flatMap(({ operations }) => operations.map(({ op }) => op)).join()')
  await page.evaluate(`${recordingLine(150)}; window.asked = []; window.hold = true`)
  const { x, y } = await page.middle(light)
  await page.press({ x, y })
  await page.carry({ x: x + 70, y })
  const now = await page.evaluate<string>(`${light}.value`)
  await page.key('b', { ctrl: true })
  await page.letGo()
  await page.evaluate('window.letGo()')
  await page.until('window.saved().segments.length === 4')
  assert.equal(await ops(), 'finish-video,split')
  await page.click('document.querySelector(".timeline-lane[data-kind=video] .timeline-item")')
  await page.evaluate(`${light}.focus()`)
  await page.key('ArrowRight', { alt: true })
  await page.until('window.asked.at(-1).name.startsWith("Mover")')
  assert.equal(await page.evaluate(`${light}.value`), now)
})

test('with a colour that waits, «Refazer» says why it does nothing, and «Desfazer» takes the colour away', { skip }, async () => {
  await open('&colour&unread#editing-color', '.color-simple')
  const light = '[...document.querySelectorAll(".color-simple input[type=range]")][0]'
  const act = (tool: string) => page.click(`document.querySelector(".desk-actions [data-tool=${tool}]")`)
  await page.evaluate('window.asked = []; window.hold = true')
  // Nobody knows yet how the version before is, so the colour cannot be made over it.
  await act('undo')
  await page.evaluate(`${light}.focus()`)
  await page.key('ArrowRight')
  assert.notEqual(await page.evaluate(`${light}.value`), '0')
  await act('redo')
  assert.match(await text('#sequence-batch [role=alert]'), /ainda está sendo gravado/)
  await act('undo')
  await page.evaluate('window.letGo()')
  await page.until('!document.querySelector(".timeline-saving")')
  await page.settle()
  assert.equal(await page.evaluate(`window.asked.flatMap(({ operations }) => operations.map(({ op }) => op)).join() + ' ' + ${light}.value`), 'undo 0')
})

test('clicking an item of the timeline opens its options', { skip }, async () => {
  await open()
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=audio] .timeline-item")[1]')
  assert.match(await text('.sequence-options h3'), /Áudio · Trecho 2/)
  assert.equal(await page.evaluate('document.querySelectorAll(".timeline-item[aria-pressed=true]").length'), 1)
  assert.ok(await page.evaluate('Boolean(document.querySelector(".options-nearby [data-tool=voice]"))'))
})

test('a change is seen at once, waits, and is only saved by «Aplicar»', { skip }, async () => {
  await open()
  await exact('split-at')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item").length === 4')
  assert.match(await text('.timeline-bar h3'), /ainda não gravado/)
  assert.match(await text('.pending-changes'), /1 mudança espera.*Dividir · trecho 1 · em 0:05,0/s)
  assert.deepEqual(await page.evaluate('window.asked.map(({ url, operations }) => [url, operations.length])'), [['preview', 1]])
  // It waits in the other areas too.
  await page.evaluate('location.hash = "editing-review"')
  await page.settle()
  assert.ok(await page.evaluate('document.querySelector(".pending-changes").getBoundingClientRect().height > 0'))
  await page.click('document.querySelector(".pending-changes .primary")')
  await page.until('location.search.includes("sequenceRevision=r3")')
  assert.equal(await page.evaluate('location.hash'), '#editing-review')
  await page.until('!document.querySelector(".pending-changes")')
})

test('«Desfazer» and «Refazer» go change by change and, with none, version by version, until something else is done', { skip }, async () => {
  const can = () => page.evaluate<string[]>('[...document.querySelectorAll(".desk-actions button:enabled")].map(button => button.dataset.tool).filter(id => id.endsWith("do"))')
  const shows = (many: number) => page.until(`document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item").length === ${many} && !document.querySelector(".pending-changes [role=status]")?.textContent.includes("…")`)
  await open()
  assert.deepEqual(await can(), ['undo'])
  await exact('split-at')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await shows(4)
  // A change that only waits comes back to the list, and nothing is saved.
  await page.evaluate('document.activeElement.blur()')
  await page.key('z', { ctrl: true })
  await shows(3)
  assert.deepEqual(await can(), ['undo', 'redo'])
  await page.key('z', { ctrl: true, shift: true })
  await shows(4)
  assert.deepEqual(await page.evaluate('window.asked.map(({ url }) => url)'), ['preview', 'preview'])
  // By the buttons: the last change is taken away, and with none it goes back a version.
  await tool('undo', '.desk-actions')
  await page.until('!document.querySelector(".pending-changes")')
  assert.equal(await items(), 3)
  await tool('undo', '.desk-actions')
  await page.until('window.asked.at(-1).url === "apply"')
  assert.deepEqual(await page.evaluate('window.asked.at(-1).operations'), [{ op: 'undo' }])
  await shows(1)
  assert.deepEqual(await can(), ['redo'])
  assert.match(await text('.timeline-bar h3'), /v3 · Primeira/)
  // Read again from the start, as after a reload: what there is to redo is in the versions.
  await page.evaluate('window.go("?sequenceRevision=r1")')
  await page.until('/v1/.test(document.querySelector(".timeline-bar h3").textContent)')
  assert.deepEqual(await can(), [])
  await page.evaluate('window.go("?sequenceRevision=r3")')
  await page.until('/v3/.test(document.querySelector(".timeline-bar h3").textContent)')
  await page.key('y', { ctrl: true })
  await shows(3)
  assert.match(await text('.timeline-bar h3'), /v4 · Versão 2/)
  assert.deepEqual(await page.evaluate('window.asked.at(-1)'), { url: 'apply', operations: [{ op: 'redo' }], name: 'Versão 2' })
  assert.deepEqual(await can(), ['undo'])
  // An edit over what was undone leaves nothing to redo.
  await page.key('z', { ctrl: true })
  await shows(1)
  await exact('split-at')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await shows(2)
  assert.deepEqual(await can(), ['undo'])
})

test('the keys of «Desfazer» and «Refazer» are of the field while the person types in it, and of the panel that is over the screen', { skip }, async () => {
  await open()
  await exact('split-at')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  await page.click('document.querySelector(".pending-actions input")')
  await page.key('z', { ctrl: true })
  await page.key('k', { ctrl: true })
  await page.until('document.querySelector(".tool-search[open]")')
  await page.key('z', { ctrl: true })
  await page.settle()
  assert.equal(await page.evaluate('document.querySelectorAll(".pending-changes ol > li").length'), 1)
  await page.key('Escape')
  await page.until('!document.querySelector(".tool-search")')
  await page.evaluate('document.activeElement.blur()')
  await page.key('z', { ctrl: true })
  await page.until('!document.querySelector(".pending-changes")')
  assert.equal(await page.evaluate('window.asked.length'), 1)
})

test('where the timeline is out of sight, neither its keys nor the ones of «Desfazer» and «Refazer» change the version', { skip }, async () => {
  await open()
  // Inside a piece, where each key of the timeline would do something.
  await page.evaluate(recordingAt(12))
  for (const area of ['editing-review', 'editing-renders']) {
    await page.evaluate(`location.hash = "${area}"`)
    await page.settle()
    await page.key('z', { ctrl: true })
    await page.key('y', { ctrl: true })
    for (const key of ['Delete', 'q', 'w']) await page.key(key)
    await page.key('b', { ctrl: true })
    await page.settle()
    assert.deepEqual(await page.evaluate('window.asked'), [], area)
  }
  await page.evaluate('location.hash = "editing-sequence"')
  await page.settle()
  await page.key('z', { ctrl: true })
  await page.until('window.asked.length === 1')
})

test('a change that the server refuses says why in the words of the form, cannot be applied and gives its place to the next', { skip }, async () => {
  await open()
  await page.evaluate('window.refuse = "Operação 1: A caixa da palavra exige captionStyle, sem o fundo da linha (box): escolha uma caixa ou a outra."')
  await exact('split-at')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes [role=alert]")')
  assert.match(await text('.pending-changes [role=alert]'), /A caixa em volta da palavra precisa de «Escolher a letra das legendas deste trecho» ligado, sem «Fundo atrás do texto»/)
  assert.equal(await page.evaluate('document.querySelector(".pending-changes .primary").disabled'), true)
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  assert.equal(await page.evaluate('document.querySelectorAll(".pending-changes ol > li").length'), 1)
})

test('Ctrl K finds a tool by any word and opens its form with the keyboard in it, and one Esc closes it, also with something written', { skip }, async () => {
  await open()
  await page.key('k', { ctrl: true })
  await page.until('document.querySelector(".tool-search[open]")')
  await page.write('zoom')
  await page.key('Escape')
  await page.until('!document.querySelector(".tool-search")')
  await page.key('k', { ctrl: true })
  await page.until('document.querySelector(".tool-search[open]")')
  await page.write('separar número')
  assert.deepEqual(await page.evaluate('[...document.querySelectorAll(".tool-search .tool-card")].map(card => card.dataset.tool)'), ['split-at'])
  await page.click('document.querySelector(".tool-search .tool-card")')
  await page.until('!document.querySelector(".tool-search") && document.activeElement.matches(".sequence-form")')
  assert.match(await text('.sequence-options h4'), /Dividir/)
})

test('the picture and the sound of the video are in sight without scrolling the timeline', { skip }, async () => {
  for (const [width, height] of [[1366, 768], [1440, 810]]) {
    await page.resize({ width, height })
    await open()
    assert.deepEqual(await page.evaluate(`(() => { const { bottom } = document.querySelector('.timeline-scroll').getBoundingClientRect()
      return ['video', 'audio'].filter(kind => document.querySelector('.timeline-lane[data-kind=' + kind + ']').getBoundingClientRect().bottom > bottom) })()`), [], `${width}×${height}`)
  }
  await page.resize()
})

test('without a version, what needs one says so, and the way to start is there', { skip }, async () => {
  await open('&empty', '.sequence-start')
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  assert.equal(await page.evaluate('document.querySelector(".desk-shelf [data-tool=split]").disabled'), true)
  assert.match(await text('.desk-shelf [data-tool=split]'), /Comece uma montagem primeiro/)
  await page.click('document.querySelector(".desk-timeline .sequence-start button")')
  await page.until('document.querySelector(".desk-shelf [name=versionName]")')
})

test('the answer to a form comes into sight, even in a column that scrolls', { skip }, async () => {
  await page.resize({ width: 1280, height: 720 })
  await open('&empty', '.sequence-start')
  await page.click('document.querySelector(".desk-timeline .sequence-start button")')
  await page.until('document.querySelector(".desk-shelf [name=versionName]")')
  await page.click('document.querySelector(".desk-shelf [name=versionName]")')
  await page.write('Montagem')
  await page.evaluate('document.querySelector(".desk-shelf .sequence-form").requestSubmit()')
  await page.until('document.querySelector(".desk-shelf .sequence-form > [role=alert]")')
  assert.equal(await page.evaluate(`(() => { const line = document.querySelector(".desk-shelf .sequence-form > [role=alert]").getBoundingClientRect(), shelf = document.querySelector(".desk-shelf").getBoundingClientRect()
    return line.top >= shelf.top && line.bottom <= shelf.bottom + 1 })()`), true)
  await page.resize()
})

test('the arrows walk inside a list, and Tab leaves it at once', { skip }, async () => {
  await open()
  const focused = () => page.evaluate<string>('(document.activeElement.getAttribute("aria-label") ?? "") + "|" + document.activeElement.textContent')
  await page.evaluate('document.querySelector(".phrases .phrase").focus()')
  await page.key('ArrowDown')
  assert.match(await focused(), /Segunda frase/)
  await page.key('Tab')
  await page.key('Tab')
  assert.match(await focused(), /Transcrever de novo/)
  await page.evaluate('document.querySelector(".timeline-lane[data-kind=video] .timeline-item").focus()')
  await page.key('End')
  assert.equal(await page.evaluate('document.activeElement === [...document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item")].at(-1)'), true)
  assert.equal(await page.evaluate('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item[tabindex=\'0\']").length'), 1)
})
