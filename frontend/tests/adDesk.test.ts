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
  assert.match(await text('.ad-unanswered'), /ainda não foi confirmada/)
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
  const apply = '(document.querySelector(".ad-form .primary").ariaDisabled === "true")'
  assert.equal(await page.evaluate(apply), true)
  await button('Aplicar música')
  assert.deepEqual([await text('.ad-notice [role=alert]'), (await asked<object[]>()).length], ['Clique em «Conferir» antes de aplicar.', 0])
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

const playing = () => page.evaluate<boolean>('!document.querySelector("video").paused')
const caption = (id: string) => page.click(`document.querySelector('[data-listen-item="${id}"]')`)
const focus = () => page.evaluate<string>('document.activeElement.dataset.listenItem ?? document.activeElement.textContent.trim() ?? document.activeElement.tagName')

test('a second click or key of the same gesture does not decide the point that opened under it', { skip }, async () => {
  await open()
  await button('Confere')
  await page.until('document.activeElement.dataset.listenItem === "R2:cut-edge:1"')
  await button('Confere')
  // The space bar has to play the new point: on the button it would decide it, unheard.
  assert.equal(await focus(), 'R2:cut-edge:1')
  await page.key('c')
  assert.deepEqual([(await asked<object[]>()).length, await chosen()], [1, 'R2:cut-edge:1'])
  // What the person opens is decided as soon as they want.
  await caption('R2:caption:1')
  await page.key('c')
  assert.deepEqual((await asked<{ url: string }[]>()).map(({ url }) => url.split('/')[4]), ['R1%3Acaption%3A1', 'R2%3Acaption%3A1'])
})

test('an answer that comes late leaves the person at the point, in the tool and in the text where they are', { skip }, async () => {
  await open()
  await page.evaluate('window.held = true')
  await page.key('c')
  await caption('R2:caption:1')
  // It stands still while it plays: a stretch that ends by itself, on a busy machine, would look like one that the answer stopped.
  await page.evaluate('window.speed = 0')
  await page.key(' ')
  await page.evaluate('window.release()')
  await page.until('document.querySelector(".ad-notice")')
  assert.deepEqual([await chosen(), await playing(), await text('.ad-notice')], ['R2:caption:1', true, 'Em «Seu cliente chama»: Gravado: a legenda confere.'])
  // In another tool it stops nothing and goes nowhere.
  await page.key('c')
  await tool('trechos')
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=video] .timeline-item")[1]')
  await page.evaluate('window.release()')
  await page.until('document.querySelector(".ad-count").textContent === "1"')
  assert.deepEqual([await playing(), await at(), await text('.desk-shelf h2')], [true, 3, 'Trechos'])
  // And the words of a search stay where they were being written.
  await open()
  await page.evaluate('window.held = true')
  await page.key('c')
  await page.key('k', { ctrl: true })
  await page.write('voz')
  await page.evaluate('window.release()')
  await page.until('document.querySelector(".ad-notice")')
  assert.deepEqual([await page.evaluate('document.activeElement.value'), await chosen()], ['voz', 'R1:caption:1'])
})

test('an answer about another ad takes nothing from this one, and a refusal waits for the person to come back', { skip }, async () => {
  await open()
  await page.evaluate('void Object.assign(window, { held: true, refused: "listening_item_not_found" })')
  await page.key('c')
  await page.evaluate('window.goTo("segunda")')
  await page.until('document.title.startsWith("Segunda") && document.querySelector("[data-listen-item]")')
  await page.key('t')
  await page.until('document.activeElement.matches(".ad-item form input")')
  await page.evaluate('window.release()')
  await page.settle()
  await page.key('c')
  assert.deepEqual([await page.evaluate('document.activeElement.matches(".ad-item form input")'), (await asked<object[]>()).length, await chosen()], [true, 1, 'R1:caption:1'])
  await page.evaluate('window.goTo("oferta")')
  await page.until('document.querySelector(".desk-notices [role=alert]")')
  assert.equal(await text('.desk-notices [role=alert]'), 'Em «Seu cliente chama»: Este ponto saiu da lista de escuta. Atualize o anúncio e escolha outro.')
  assert.equal(await page.evaluate('document.querySelector(".ad-unanswered")'), null)
  await button('Entendi', '.desk-notices')
  assert.equal(await page.evaluate('document.querySelector(".desk-notices .ad-trouble")'), null)
})

test('the point that was asked for stays while the video changes or has not opened yet', { skip }, async () => {
  await open('&aba=trilha', '.ad-version button')
  await button('Ouvir esta versão')
  await page.until('document.querySelector("video").src.includes("output=v1")')
  await page.click('document.querySelectorAll(".timeline-lane[data-kind=points] .timeline-item")[2]')
  await page.until('!document.querySelector("video").src.includes("output")')
  assert.ok(Math.abs(await at() - 3.7) < .01, `foi a ${await at()}`)
  await tool('trilha')
  await button('Voltar ao vídeo do anúncio', '.stage-bar')
  assert.ok(Math.abs(await at() - 3.7) < .01, `voltou a ${await at()}`)
  await open('&closed')
  await caption('R2:caption:1')
  await page.evaluate('window.openVideo()')
  assert.ok(Math.abs(await at() - 3.7) < .01, `abriu em ${await at()}`)
})

test('reading again brings the video and the sheet that the agent made again, and changes nothing when they are the same', { skip }, async () => {
  await open('&sheet&aba=previa', '.ad-sheet img')
  const files = () => page.evaluate<string[]>('[document.querySelector("video").src, document.querySelector(".ad-sheet img").src]')
  const [video] = await files()
  await button('Atualizar', '.desk-actions')
  await page.until('document.querySelector(".desk-actions button").textContent === "Atualizar"')
  assert.equal((await files())[0], video)
  const [, sheet] = await files()
  await page.evaluate('window.made = "Tue, 29 Dec 2026 11:00:00 GMT"')
  await button('Atualizar', '.desk-actions')
  await page.until(`document.querySelector("video").src.includes("file=") && document.querySelector(".ad-sheet img").src !== ${JSON.stringify(sheet)}`)
  assert.match(await page.evaluate(`fetch(document.querySelector(".ad-sheet img").src).then(answer => answer.text())`), /11:00:00/)
  await tool('escuta')
  assert.ok(Math.abs(await at() - 0) < .01)
})

test('whoever plays sees the video, also when the sheet was in its place', { skip }, async () => {
  const seen = () => page.evaluate<string>('document.querySelector(".stage-views [aria-pressed=true]").textContent')
  await open('&sheet')
  for (const play of [() => page.key('r'), () => page.key(' '), () => button('Tocar trecho')]) {
    await button('Quadros', '.stage-views')
    // On the button that was just pressed the space bar is of the button.
    await page.evaluate('document.activeElement.blur()')
    assert.deepEqual([await seen(), await playing()], ['Quadros', false])
    await play()
    assert.deepEqual([await seen(), (await asked<number[]>('window.played')).at(-1)], ['Vídeo', .7])
  }
  await tool('trilha')
  await page.until('document.querySelector(".ad-version button")')
  await button('Quadros', '.stage-views')
  await button('Ouvir esta versão')
  assert.equal(await seen(), 'Vídeo')
})

test('a stretch stops where it ends', { skip }, async () => {
  await open()
  await page.evaluate('window.speed = 0')
  await page.key(' ')
  await page.evaluate('document.querySelector("video").currentTime = 1.99')
  await page.settle()
  assert.equal(await playing(), true)
  await page.evaluate('document.querySelector("video").currentTime = 2.01')
  await page.until('document.querySelector("video").paused')
  assert.equal(await at(), 2)
})

test('the video has its volume and the whole screen, and a song that cannot be used says which note it lacks', { skip }, async () => {
  await open('&aba=trilha', '.ad-track')
  assert.match(await text('.ad-track:has([value=perdida])'), /A nota de licença não foi encontrada · nota de licença: perdida\.txt/)
  await page.evaluate('document.querySelector(".ad-screen-tools input").focus()')
  await page.key('Home')
  assert.equal(await page.evaluate('document.querySelector("video").volume'), 0)
  await button('Tela cheia')
  await page.until('document.fullscreenElement?.contains(document.querySelector("video")) && document.fullscreenElement.querySelector(".stage-play")')
  await page.key(' ')
  assert.deepEqual([await playing(), await page.evaluate('Boolean(document.fullscreenElement)')], [true, true])
  await button('Tela cheia')
  await page.until('!document.fullscreenElement')
})

test('the keyboard stays where it was after each act, and never goes back to the top of the page', { skip }, async () => {
  const press = async (name: string, inside?: string) => {
    await page.evaluate(`[...document.querySelectorAll(${JSON.stringify(`${inside ?? '.desk'} button`)})].find(button => button.textContent.trim() === ${JSON.stringify(name)}).focus()`)
    await page.evaluate('document.activeElement.click()')
    await page.settle()
    return focus()
  }
  await open()
  assert.equal(await press('Atualizar', '.desk-actions'), 'Atualizar')
  await press('Trocar legenda')
  assert.equal(await press('Cancelar'), 'Trocar legenda')
  await page.evaluate('window.lost = true')
  await page.key('c')
  await page.until('document.querySelector(".ad-unanswered")')
  assert.equal(await press('Descartar'), 'R1:caption:1')
  await tool('vozes')
  await page.until('document.querySelector(".ad-voices .ad-word")')
  assert.equal(await press('Voltar à linha do tempo'), 'Ver o mapa de vozes')
  assert.equal(await press('Ver o mapa de vozes'), 'Voltar à linha do tempo')
  await tool('trilha')
  await page.click('document.querySelector(".ad-track input[value=calma]")')
  assert.equal(await press('Conferir'), 'Conferir')
  await page.until('document.querySelector(".ad-plan")')
  assert.equal(await press('Aplicar música'), 'Aplicar música')
  await page.key('k', { ctrl: true })
  await page.write('resumo')
  await page.key('Enter')
  assert.equal(await page.evaluate('document.activeElement.className + document.activeElement.ariaLabel'), 'desk-shelfResumo')
})

test('an ad that cannot be read stays in the list, and leaving an ad reads the list again', { skip }, async () => {
  await open('&list', '.editing-sources li')
  assert.match(await text('.editing-sources li:nth-child(2)'), /quebrado.*Não pode ser lido/)
  assert.match(await text('.editing-sources li'), /3 de 3 a decidir/)
  await page.evaluate('window.goTo("")')
  await page.until('/2 de 3 a decidir/.test(document.querySelector(".editing-sources li").textContent)')
})
