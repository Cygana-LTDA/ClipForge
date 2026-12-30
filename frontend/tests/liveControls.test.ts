import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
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

test('a form opened before the answer to the last change waits for it, and does not put the old value back', { skip }, async () => {
  const piece = (index: number) => page.click(`document.querySelectorAll('.timeline-lane[data-kind=video] .timeline-item')[${index}]`)
  const waits = (name: string) => page.evaluate<boolean>(`${field(name)}.matches(':disabled')`)
  const write = async (name: string, words: string) => { await page.click(field(name)); await page.key('a', { ctrl: true }); await page.write(words); await page.key('Tab') }
  const answer = async () => { await page.evaluate('window.letGo()'); await settled() }
  await open('&colour')
  await piece(1)
  await tool('Encaixe', 'crop')
  await page.evaluate('window.hold = true')
  await write('top', '0.2')
  assert.equal(await waits('top'), false)
  await piece(0)
  await piece(1)
  assert.equal(await waits('bottom'), true)
  // The colour sends the whole finishing of the picture, so it waits too: what the hand does there is saved after the answer, over it.
  const light = '[...document.querySelectorAll(".color-simple label")].find(item => item.textContent.startsWith("Luz")).control'
  await page.evaluate('location.hash = "editing-color"')
  await page.until(light)
  await page.evaluate(`${light}.focus()`)
  await page.key('ArrowUp')
  const lighter = Number(await page.evaluate(`${light}.value`))
  assert.notEqual(lighter, 0)
  await page.evaluate('location.hash = "editing-sequence"')
  await answer()
  await page.until('window.saved().assembly.segments[1].videoFinish.settings.grade')
  await settled()
  assert.equal(await page.evaluate('window.saved().assembly.segments[1].videoFinish.settings.grade.layers[0].values.exposure'), lighter)
  await write('bottom', '0.1')
  await settled()
  assert.deepEqual(await page.evaluate('(({ top, bottom }) => [top, bottom])(window.saved().assembly.segments[1].videoFinish.settings.crop)'), [.2, .1])
  // What a tool brings chosen is still done, once the answer is there.
  await page.evaluate('window.hold = true')
  await write('left', '0.3')
  await tool('Encaixe', 'full-screen')
  await answer()
  await page.until('window.saved().assembly.segments[1].videoFinish.settings.fit === "fill"')
  await settled()
  assert.equal((await saves()).length, 5)
  // And if the person leaves before that, the form says that it was not done.
  await page.evaluate('window.hold = true')
  await tool('Encaixe', 'crop')
  await write('left', '0.2')
  await tool('Encaixe', 'full-screen')
  await piece(0)
  assert.match(await page.evaluate('document.querySelector(".sequence-options [role=alert]")?.textContent ?? ""'), /escolheu antes não entrou/)
  await answer()
  assert.equal((await saves()).length, 6)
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

/** The files that the page has when it opens next: a recording of one colour with a tone, and an orange square that is half see-through. */
async function withFiles() {
  await open()
  const film = execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=0x3080D0:s=320x180:r=30:d=2', '-f', 'lavfi', '-i', 'sine=440:d=2', '-c:v', 'libvpx', '-deadline', 'realtime', '-c:a', 'libvorbis', '-f', 'webm', '-'])
  await page.evaluate(`(() => { const square = document.createElement('canvas'); square.width = square.height = 40
    const context = square.getContext('2d'); context.fillStyle = 'rgb(240 140 20 / .5)'; context.fillRect(0, 0, 40, 40)
    sessionStorage.files = JSON.stringify({ '/projects/p/video': 'data:video/webm;base64,${film.toString('base64')}', '/projects/p/sequence/broll-assets/file/content': square.toDataURL() }) })()`)
}
/** The colour of the stage at a height of it, from 0 to 1. */
const colour = `(height => { const canvas = document.querySelector('.stage-screen canvas'); return [...canvas.getContext('2d').getImageData(canvas.width / 2, canvas.height * height, 1, 1).data].slice(0, 3) })`
const isNear = (told: number[], height: number) => `${colour}(${height}).every((value, index) => Math.abs(value - ${JSON.stringify(told)}[index]) < 12)`

test('the stage has the recording, its blur behind it and its sound', { skip }, async () => {
  await withFiles()
  await open('&files&soft')
  await page.until(isNear([48, 128, 208], .5))
  await page.until(isNear([48, 128, 208], .05))
  // What goes to the speakers is heard by the test, and by nobody else.
  await page.evaluate(`(() => { const connect = AudioNode.prototype.connect
    AudioNode.prototype.connect = function (to, ...rest) { return connect.call(this, to instanceof AudioDestinationNode ? window.ear ??= this.context.createAnalyser() : to, ...rest) } })()`)
  await page.click('document.querySelector(".stage-play")')
  await page.until('(() => { const wave = new Float32Array(window.ear.fftSize); window.ear.getFloatTimeDomainData(wave); return wave.some(value => Math.abs(value) > .01) })()')
  await page.click('document.querySelector(".stage-play")')
})

test('an image that did not come because the server went away says so and comes with «Tentar de novo», with its see-through parts as in the render', { skip }, async () => {
  await withFiles()
  await open('&files&layers&logo')
  await page.until(isNear([48, 128, 208], .5))
  await page.evaluate('window.away = true')
  await page.evaluate(`(() => { const line = document.querySelector('.timeline-ruler input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(line, 375); line.dispatchEvent(new Event('input', { bubbles: true })) })()`)
  await page.until('/não respondeu/.test(document.querySelector(".stage-problem")?.textContent)')
  assert.doesNotMatch(await page.evaluate('document.querySelector(".stage-edited").textContent'), /navegador não/)
  await page.evaluate('window.away = false')
  await page.click('document.querySelector(".stage-problem button")')
  await page.until(isNear([240, 140, 20], .5))
  assert.equal(await page.evaluate('document.querySelector(".stage-problem")'), null)
})

test('what was just changed is saved when another tool takes the place of the form', { skip }, async () => {
  await open()
  await tool('Som', 'mix-track')
  await page.click(slider('trackGain'))
  await page.until('window.saved().assembly.tracks[1].mix')
  const before = (await saves()).length
  await page.key('ArrowRight')
  await page.evaluate(`document.querySelector('.desk-shelf [data-tool="sound-fade"]').click()`)
  await page.until(`window.asked.filter(({ url }) => url === 'apply').length > ${before}`)
  await settled()
  // The same without the focus in the form, whose leaving would save it too.
  await tool('Som', 'mix-track')
  assert.equal(await page.evaluate('window.saved().assembly.tracks[1].mix.muted'), false)
  await page.evaluate(`document.activeElement.blur(); ${field('trackMuted')}.click(); document.querySelector('.desk-shelf [data-tool="sound-fade"]').click()`)
  await page.until('window.saved().assembly.tracks[1].mix.muted')
})

test('a change made while the hand holds a control stays on the screen when it lets go', { skip }, async () => {
  await open()
  await page.evaluate(recordingAt(5))
  await tool('Som', 'mix-track')
  await carry('trackGain')
  await page.until('window.asked.length > 0')
  await page.settle()
  await page.evaluate('window.hold = true')
  await page.evaluate('[...document.querySelectorAll(".timeline-bar button")].find(button => button.textContent === "Dividir").click()')
  await page.settle()
  const pieces = () => page.evaluate('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item").length')
  assert.equal(await pieces(), 4)
  await page.letGo()
  assert.equal(await pieces(), 4)
  await page.evaluate('window.letGo()')
  await settled()
  assert.deepEqual([await pieces(), await page.evaluate('window.saved().assembly.tracks[1].mix.gain')], [4, 12])
})
