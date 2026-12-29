import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

/** A vertical ad in the screen of Edição: every tool in its place, the listening by the keyboard, and a timeline that leads and does not cut. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
let opened = 0
const open = async (rest = '', ready = '[data-listen-item]') => { await page.open(`?n=${++opened}${rest}`); await page.until(`document.querySelector(${JSON.stringify(ready)})`) }
if (browser) {
  page = await openPage('adDesk.tsx')
  after(() => page.close())
  await open()
}
const text = (selector: string) => page.evaluate<string>(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`)
const tool = (id: string) => page.click(`document.querySelector('.desk-rail [data-tool="${id}"]')`)
const button = (name: string, inside = '.desk') => page.click(`[...document.querySelectorAll(${JSON.stringify(`${inside} button`)})].find(button => button.textContent.trim() === ${JSON.stringify(name)})`)
const chosen = () => page.evaluate<string>('document.querySelector("[data-listen-item][aria-current]")?.dataset.listenItem')
const at = () => page.evaluate<number>('document.querySelector("video").currentTime')
const asked = <T,>(what = 'window.asked') => page.evaluate<T>(what)

test('every tool fits the window without scrolling the page, and says what it is', { skip }, async () => {
  for (const [width, height] of [[1366, 768], [1280, 720]]) {
    await page.resize({ width, height })
    for (const [id, name] of [['escuta', 'Escuta'], ['vozes', 'Vozes'], ['trechos', 'Trechos'], ['trilha', 'Trilha'], ['previa', 'Quadros'], ['resumo', 'Resumo']]) {
      await tool(id)
      const seen = await page.evaluate<{ page: number[]; name: string; drawn: number; asked: string | null; empty: string[] }>(`({ page: [document.documentElement.scrollWidth, document.documentElement.scrollHeight], name: document.querySelector('.desk-shelf h2').textContent,
        drawn: document.querySelectorAll('.desk-shelf .tool-example *').length, asked: new URLSearchParams(location.search).get('aba'), empty: ['.desk-shelf', '.desk-stage', '.desk-options', '.desk-timeline'].filter(region => !document.querySelector(region)?.innerText.trim()) })`)
      assert.deepEqual([seen.page, seen.name, seen.asked, seen.empty], [[width, height], name, id, []])
      assert.ok(seen.drawn > 1, `${name} está sem exemplo`)
      // What decides is in sight without scrolling its column.
      if (id === 'escuta' || id === 'trilha') assert.ok(await page.evaluate(`(() => { const button = document.querySelector('.ad-decide button').getBoundingClientRect(); return button.bottom <= document.querySelector('.desk-options').getBoundingClientRect().bottom })()`), `${name}: a decisão ficou fora da vista`)
    }
  }
  await page.resize()
})

test('the listening by the keyboard: the stretch plays to its end, a decision goes to the next one, and a key held down decides once', { skip }, async () => {
  await open()
  assert.equal(await text('.ad-count'), '3')
  await page.until('Math.abs(document.querySelector("video").currentTime - .7) < .01')
  await page.key(' ')
  await page.until('document.querySelector("video").paused && document.querySelector("video").currentTime === 2')
  await page.key('c')
  await page.until('document.activeElement.dataset.listenItem === "R2:cut-edge:1"')
  // The finger is still on the key when the next one opens: it repeats, and what nobody heard is not decided.
  await page.evaluate(`document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'c', repeat: true, bubbles: true }))`)
  const [first, ...rest] = await asked<{ url: string; key: string; body: object }[]>()
  assert.deepEqual([first.url, first.body, rest], ['/vertical-ads/oferta/listening/R1%3Acaption%3A1/decision', { decision: 'confirmed' }, []])
  assert.ok(first.key)
  // The focus went with the choice: this space plays the new one, from a little before it, and does not press «Confere» again.
  await page.key(' ')
  assert.ok(Math.abs((await asked<number[]>('window.played')).at(-1)! - 2.9) < .01)
  assert.equal((await asked<object[]>()).length, 1)
  // The caption does not mend a cut, so the key does nothing there.
  await page.key('t')
  assert.equal(await page.evaluate('document.querySelector(".ad-item form")'), null)
  await page.key('j')
  assert.equal(await chosen(), 'R2:caption:1')
  await page.key('t')
  await page.until('document.activeElement.matches(".ad-item form input")')
  await page.evaluate('document.activeElement.select()')
  // The keys of the listening are letters here.
  await page.write('ck')
  await button('Gravar troca')
  await page.until('document.querySelector(".ad-count").textContent === "1"')
  assert.deepEqual((await asked<{ body: object }[]>()).at(-1)!.body, { decision: 'replace-caption', caption: 'ck' })
})

test('a decision without an answer waits, goes again with the same key, and no other one passes in front', { skip }, async () => {
  await open()
  await page.evaluate('window.lost = true')
  await page.key('c')
  await page.until('document.querySelector(".ad-unanswered")')
  await tool('resumo')
  await tool('escuta')
  assert.match(await text('.ad-unanswered'), /ainda não teve resposta/)
  await page.key('j')
  await page.key('c')
  assert.equal((await asked<object[]>()).length, 1)
  await button('Enviar de novo')
  await page.until('!document.querySelector(".ad-unanswered")')
  const [before, again] = await asked<{ key: string; url: string }[]>()
  assert.deepEqual([again.key, again.url], [before.key, before.url])
})

test('the timeline leads to a point and opens it, and has nothing that cuts', { skip }, async () => {
  await open('&aba=resumo', '.timeline-item')
  assert.match(await text('.desk-timeline'), /Quem monta este anúncio é o agente\. Peça a mudança a ele\./)
  assert.equal(await page.evaluate('document.querySelectorAll(".desk-timeline [data-edge], .desk-timeline [data-tool]").length'), 0)
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=points] .timeline-item")[2]')
  assert.deepEqual([await text('.desk-shelf h2'), await chosen()], ['Escuta', 'R2:caption:1'])
  assert.ok(Math.abs(await at() - 3.7) < .01)
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item")[1]')
  assert.deepEqual([await text('.desk-shelf h2'), await text('.desk-options h3'), await at()], ['Trechos', 'Trecho R2', 3])
})

test('the map of the voices takes the place of the timeline and gives it back', { skip }, async () => {
  await open('&aba=vozes', '.ad-voices .ad-word')
  assert.equal(await page.evaluate('document.querySelectorAll(".ad-voices [data-kind=words] [data-speaker=offscreen]").length'), 1)
  await button('Voltar à linha do tempo')
  assert.equal(await text('.desk-timeline h3 span'), 'Linha do tempo')
  await button('Ver o mapa de vozes')
  assert.ok(await page.evaluate('Boolean(document.querySelector(".ad-voices"))'))
})

test('the music is checked before it is applied, any change asks to check again, and a refusal is in plain words', { skip }, async () => {
  await open('&aba=trilha', '.ad-track input')
  assert.equal(await page.evaluate('document.querySelector(".ad-track input[value=sem]").disabled'), true)
  await page.click('document.querySelector(".ad-track input[value=calma]")')
  assert.deepEqual(await page.evaluate('[...document.querySelectorAll(".ad-form :is(select, input)")].map(field => field.value)'), ['R2', '', '002 - Oferta.mp4'])
  const apply = 'document.querySelector(".ad-form .primary").disabled'
  assert.equal(await page.evaluate(apply), true)
  await button('Conferir')
  await page.until(`!${apply}`)
  assert.match(await text('.ad-plan'), /002 - Oferta\.mp4.*no começo do trecho R2 \(o que você escolheu\)/)
  assert.ok(await page.evaluate('(() => { const plan = document.querySelector(".ad-plan h4").getBoundingClientRect(), column = document.querySelector(".desk-options").getBoundingClientRect(); return plan.top >= column.top && plan.bottom <= column.bottom })()'), 'a conferência ficou fora da vista')
  await page.click('document.querySelectorAll(".ad-form input")[0]')
  await page.write('5')
  assert.equal(await page.evaluate(apply), true)
  // What is half done stays while the person looks at another tool.
  await tool('escuta')
  await tool('trilha')
  await button('Conferir')
  await page.until(`!${apply}`)
  await button('Aplicar música')
  await page.until('document.querySelector(".ad-trouble [role=alert]")')
  assert.equal(await text('.ad-trouble [role=alert]'), 'Já existe um vídeo com esse nome. Escolha outro.')
  const sent = await asked<{ url: string; key: string; body: object }[]>()
  assert.deepEqual(sent.at(-1)!.body, { trackId: 'calma', outputName: '002 - Oferta.mp4', dropOn: 'R2', dropAt: 5 })
  assert.ok(sent.at(-1)!.key)
})

test('Ctrl K finds a tool of the ad, and an ad that does not open says why without the words of the file', { skip }, async () => {
  await open()
  await page.key('k', { ctrl: true })
  await page.until('document.querySelector(".tool-search[open]")')
  await page.write('licença')
  await page.key('Enter')
  await page.until('document.querySelector(".desk-shelf h2").textContent === "Trilha"')
  await open('&ad=broken', '.ad-closed [role=alert]')
  assert.equal(await text('.ad-closed [role=alert]'), 'O plano deste anúncio tem um defeito e não pode ser lido. Peça ao agente para corrigir.')
  assert.ok(await page.evaluate('document.querySelector(".ad-closed [role=alert]").offsetWidth > 300'), 'a frase ficou espremida')
  assert.deepEqual(await page.evaluate('[document.querySelector(".ad-closed details").open, document.querySelector(".ad-closed details").textContent.includes("$.version")]'), [false, true])
})
