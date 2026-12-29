import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

/** A video, a check or a package is always made of a version that has all that the screen shows. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
if (browser) {
  page = await openPage('editingDesk.tsx')
  after(() => page.close())
}
async function open() {
  await page.open(`?n=${++opened}`)
  await page.until('document.querySelector(".timeline-item") && document.querySelector(".options-nearby")')
  await page.evaluate(`(() => { const video = document.querySelector('.stage-source video'); video.currentTime = 25; video.dispatchEvent(new Event('seeked')) })()`)
  await page.settle()
}
const split = () => page.key('b', { ctrl: true })
const submit = 'document.querySelector("[aria-label=Exportar] button[type=submit]")'
/** The button of «Exportar», and what is said beside it. */
async function video() {
  await page.evaluate('location.hash = "editing-review"')
  await page.click('document.querySelector("[data-tool=export]")')
  await page.until(submit)
  return state()
}
const state = () => page.evaluate<[string, boolean, string]>(`[${submit}.textContent, ${submit}.disabled, ${submit}.closest('form').querySelector('.sequence-refused')?.textContent ?? '']`)
const checked = () => page.evaluate<string[]>('window.checked')
const press = (words: string) => page.click(`[...document.querySelectorAll('.pending-changes button')].find(item => item.textContent === ${JSON.stringify(words)})`)

test('the video waits for the gesture that is being saved, and has it', { skip }, async () => {
  await open()
  await page.evaluate('window.hold = true')
  await split()
  assert.deepEqual(await video(), ['Esperando gravar…', true, ''])
  // Not by the keyboard either.
  await page.evaluate(`${submit}.form.requestSubmit()`)
  await page.settle()
  assert.deepEqual(await checked(), [])
  await page.evaluate('window.letGo()')
  await page.until(`!${submit}.disabled`)
  await page.click(submit)
  await page.until('window.checked.length')
  assert.deepEqual(await checked(), ['r3'])
})

test('with the network down it is off and says why, until the gesture is saved', { skip }, async () => {
  await open()
  await page.evaluate('window.drop = true')
  await split()
  await page.until('document.querySelector(".pending-error")')
  const [, off, why] = await video()
  assert.ok(off)
  assert.match(why, /ainda não foi gravado.*não respondeu.*Tentar de novo/)
  await page.evaluate('location.hash = "sequence-review-context"')
  await page.until('document.querySelector(".sequence-context button[type=submit]")')
  assert.ok(await page.evaluate('document.querySelector(".sequence-context button[type=submit]").disabled'))
  assert.equal(await page.evaluate('[...document.querySelectorAll(".sequence-context a")].filter(item => /pacote/.test(item.textContent)).length'), 0)
  await press('Tentar de novo')
  assert.equal((await video())[2], '')
  await page.until(`!${submit}.disabled`)
  await page.click(submit)
  await page.until('window.checked.length')
  assert.deepEqual(await checked(), ['r3'])
})

test('it is off after a gesture that was refused, until the person has seen that, and with a change that waits for «Aplicar»', { skip }, async () => {
  await open()
  await page.evaluate('window.refuse = "Outra camada está no caminho."')
  await split()
  await page.until('document.querySelector(".pending-error")')
  const [, off, why] = await video()
  assert.ok(off)
  assert.match(why, /«Dividir · trecho 3» não foi feito.*Entendi/)
  await press('Entendi')
  assert.deepEqual(await state(), ['Gerar o vídeo', false, ''])
  assert.equal(await page.evaluate('document.querySelector(".pending-error")'), null)

  await page.evaluate('location.hash = "editing-sequence"')
  await page.settle()
  await page.click('[...document.querySelectorAll(".desk-rail button")].find(button => button.textContent === "Trechos")')
  await page.click('document.querySelector(".desk-shelf [data-tool=split-at]")')
  await page.click('document.querySelector(".sequence-options button[type=submit]")')
  await page.until('document.querySelector(".pending-changes .primary:enabled")')
  const [, waits, what] = await video()
  assert.ok(waits)
  assert.match(what, /Aplique ou tire antes/)
  await press('Aplicar')
  await page.until(`!${submit}.disabled`)
  assert.equal((await state())[2], '')
})
