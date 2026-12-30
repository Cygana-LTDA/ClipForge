import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

/** «Cortes do projeto» and «Novo corte», as the person reads and fills them. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
/** `at`: the anchor of the panel. The number makes each address new, or the browser would only change the anchor of the page that is open. */
const open = async (query = '', at = 'editing-renders') => { await page.open(`?n=${++opened}${query}#${at}`); await page.until('document.querySelector("#editing-renders")') }
if (browser) {
  // Here, as in colorArea.test.ts: the time that the browser takes to start is not of the first test.
  page = await openPage('projectEditor.tsx')
  after(() => page.close())
  await open()
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)}).textContent`)

test('the state of a cut is said in Portuguese, and one cut is not «1 cortes»', { skip }, async () => {
  for (const [status, words] of [['queued', 'Na fila'], ['draft', 'Rascunho'], ['rendering', 'Sendo gerado'], ['completed', 'Pronto'], ['failed', 'Falhou']]) {
    await open(`&clip=${status}`)
    assert.equal(await text('.clip .status'), words)
  }
  assert.equal(await text('#editing-renders .heading-row span'), '1 corte')
  assert.match(await text('.project-summary p'), / · 1 corte · /)
  await open('&clips=2')
  assert.equal(await text('#editing-renders .heading-row span'), '2 cortes')
  assert.match(await text('.project-summary p'), / · 2 cortes · /)
})

test('a project opened with the ClipForge closed says so in Portuguese, and one button opens it and reads the list', { skip }, async () => {
  await page.open(`?n=${++opened}&away#editing-renders`)
  await page.until('document.querySelector("[role=alert]")')
  assert.match(await text('[role=alert]'), /^O projeto não abriu\. O ClipForge não respondeu\. Veja se ele está aberto/)
  await page.evaluate('window.away = false')
  await page.click('document.querySelector(".notice button")')
  await page.until('document.querySelector("#editing-renders") && window.listed === 1')
})

test('a cancelled cut can be asked again, and its card says at once that it waits', { skip }, async () => {
  await open('&clip=cancelled')
  assert.equal(await text('.clip .status'), 'Cancelado')
  await page.click('[...document.querySelectorAll(".clip button")].find(button => button.textContent === "Tentar novamente")')
  await page.until('document.querySelector(".clip .status").textContent === "Na fila"')
  assert.equal(await page.evaluate('window.asked[0].url'), '/clips/c1/render')
})

test('the bar of a cut shows what the server says between the start and the end', { skip }, async () => {
  await open()
  assert.equal(await page.evaluate('document.querySelector("[aria-label=\\"Progresso do render\\"]").value'), 5)
  await page.evaluate('window.drawn = 47')
  await page.until('document.querySelector("[aria-label=\\"Progresso do render\\"]").value === 47')
  assert.match(await text('.render-feedback [role=status]'), /Gerando o corte · 47%/)
})

test('a new cut takes the thousandths of a second as they were typed', { skip }, async () => {
  await open('', 'editing-cut')
  const fill = (name: string, value: string) => page.evaluate(`document.querySelector('.clip-form [name=${name}]').value = ${JSON.stringify(value)}`)
  await fill('start', '1.234')
  await fill('end', '9.876')
  assert.equal(await page.evaluate('document.querySelector(".clip-form form").checkValidity()'), true)
  await page.click('document.querySelector(".clip-form button.primary")')
  await page.until('window.asked.length')
  const [{ url, body }] = await page.evaluate<{ url: string; body: { startSeconds: number; endSeconds: number } }[]>('window.asked')
  assert.deepEqual([url, body.startSeconds, body.endSeconds], ['/projects/p/clips', 1.234, 9.876])
})

test('a batch says how many went and how many did not, one or many', { skip }, async () => {
  await open('', 'editing-cut')
  await page.evaluate('document.querySelector(".clip-form [name=batch]").value = "0 | 3\\n4 | 99"')
  await page.click('document.querySelector(".clip-form button.primary")')
  await page.until('document.querySelector(".notice.error")')
  assert.equal(await text('.notice.error'), '1 corte da lista não pôde ser criado.')
})
