import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
if (browser) {
  page = await openPage('narrationPanel.tsx')
  after(() => page.close())
  await page.open('')
}
/** What the API says now, read by the button of the panel, and not by the clock of its own questions. */
const see = async (canGenerate: boolean, ...jobs: string[]) => {
  await page.evaluate(`window.narration = { canGenerate: ${canGenerate}, jobs: ${JSON.stringify(jobs.map(id => ({ id, status: 'running' })))} }`)
  await page.click('[...document.querySelectorAll("button")].find(button => button.textContent === "Atualizar narração")')
  await page.until(`document.querySelectorAll(".production-media-item").length === ${jobs.length} && ![...document.querySelectorAll("[role=status]")].some(line => line.textContent.startsWith("Consultando voz"))`)
  return page.evaluate<{ off: boolean; jobs: string[]; cancels: number }>(`({
    off: [...document.querySelectorAll('button')].find(button => button.textContent === 'Pré-visualizar geração').matches(':disabled'),
    jobs: [...document.querySelectorAll('.production-media-item strong')].map(line => line.textContent),
    cancels: [...document.querySelectorAll('button')].filter(button => button.textContent === 'Cancelar geração').length })`)
}

test('another narration may be asked for while the cancelled one stops, and not while one is being made', { skip }, async () => {
  assert.deepEqual(await see(false, 'a'), { off: true, jobs: ['Em execução'], cancels: 1 })
  assert.deepEqual(await see(true, 'a'), { off: false, jobs: ['Cancelando'], cancels: 0 })
  assert.deepEqual(await see(false, 'b', 'a'), { off: true, jobs: ['Em execução', 'Cancelando'], cancels: 1 })
})
