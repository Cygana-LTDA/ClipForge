import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
if (browser) {
  page = await openPage('projectImport.tsx')
  after(() => page.close())
  await page.open('')
}
const choose = (name: string) => page.evaluate(`{
  const files = new DataTransfer(), input = document.querySelector('input[name=file]')
  files.items.add(new File(['x'], '${name}', { type: 'video/mp4' }))
  input.files = files.files
  input.dispatchEvent(new Event('change', { bubbles: true }))
  document.querySelector('input[name=authorizationConfirmed]').checked = true
}`)
const send = async (times: number) => {
  await page.click('document.querySelector("input[name=file]").form.querySelector("button")')
  await page.until(`window.sent.length === ${times}`)
}
const openForm = async () => {
  await page.click('document.querySelector(".topbar-import")')
  await page.click('[...document.querySelectorAll("button")].find(button => button.textContent === "Arquivo local")')
  await page.until('document.querySelector("input[name=file]")')
}

test('sending again after a failure keeps the request, and another file, or sending after it worked, is a new one', { skip }, async () => {
  await openForm()
  await choose('a.mp4')
  await send(1)
  await page.until('document.querySelector("[role=alert]")')
  await send(2)
  await page.until('document.querySelector("[role=alert]")')
  await choose('b.mp4')
  await page.evaluate('window.broken = false')
  await send(3)
  // The form is only hidden after it worked, with the same file still in it.
  await page.until('document.querySelector(".modal-backdrop").parentElement.hidden')
  await openForm()
  await send(4)
  const [first, again, other, later] = await page.evaluate<string[]>('window.sent')
  assert.match(first, /^[0-9a-f-]{36}$/)
  assert.equal(again, first)
  assert.equal(new Set([first, other, later]).size, 3)
})
