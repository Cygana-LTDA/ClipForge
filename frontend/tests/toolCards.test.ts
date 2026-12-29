import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { adTools, tools as projectTools } from '../src/sequence/tools/tools.ts'
import { browser, openPage } from './support/browserPage.ts'

const tools = [...projectTools, ...adTools]
/** What the person sees of each tool: the example, the icon, the name and the phrase. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
if (browser) {
  page = await openPage('toolCards.tsx')
  after(() => page.close())
  await page.open()
}

test('every tool shows an example, an icon, its name and what it does', { skip }, async () => {
  const cards = await page.evaluate<{ id: string; drawn: number; example: number; icon: string; name: string; phrase: string }[]>(`[...document.querySelectorAll('.tool-card')].map(card => ({
    id: card.dataset.tool, drawn: card.querySelectorAll('.tool-example *').length, example: card.querySelector('.tool-example')?.getBoundingClientRect().height ?? 0,
    icon: card.querySelector('.tool-icon path')?.getAttribute('d') ?? '', name: card.querySelector('.tool-card-name').textContent, phrase: card.querySelector('small').textContent }))`)
  assert.deepEqual(cards.map(card => card.id), tools.map(tool => tool.id))
  for (const [index, card] of cards.entries()) {
    assert.ok(card.drawn > 1 && card.example > 40, `${card.id} está sem exemplo`)
    assert.ok(card.icon, `${card.id} está sem ícone`)
    assert.deepEqual([card.name, card.phrase], [tools[index].name, tools[index].phrase])
  }
})

const moving = 'getComputedStyle(document.querySelector(\'[data-tool="zoom-in"] .tool-example .example-go\')).animationPlayState'
test('the example moves under the keyboard, and stays still when the person turned it off', { skip }, async () => {
  await page.open()
  assert.equal(await page.evaluate(moving), 'paused')
  // As the Tab leaves it: a focus that came from the keyboard.
  await page.key('Tab')
  await page.evaluate('document.querySelector(\'[data-tool="zoom-in"].tool-card\').focus()')
  assert.equal(await page.evaluate(moving), 'running')
  await page.open('?examples=off')
  await page.key('Tab')
  await page.evaluate('document.querySelector(\'[data-tool="zoom-in"].tool-card\').focus()')
  assert.equal(await page.evaluate(moving), 'paused')
})

test('a button of the bar shows its example to the keyboard, and Esc takes it away', { skip }, async () => {
  await page.open()
  await page.key('Tab')
  await page.until('document.querySelector(".tool-tip")')
  assert.match(await page.evaluate<string>('document.querySelector(".tool-tip").textContent'), /Dividir/)
  assert.ok(await page.evaluate('Boolean(document.querySelector(".tool-tip .tool-example"))'))
  await page.key('Escape')
  await page.until('!document.querySelector(".tool-tip")')
  assert.equal(await page.evaluate('document.activeElement.dataset.tool'), 'split')
  await page.click('document.querySelector(".tool-button")')
  assert.deepEqual(await page.evaluate('window.opened'), ['split'])
})
