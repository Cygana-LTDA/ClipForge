import assert from 'node:assert/strict'
import { after, test } from 'node:test'
import { browser, openPage } from './support/browserPage.ts'

/** The layers over a template, in the list and in the editor of the scenes: what the document has is on the screen, and what is on the screen can be changed. */
let page: Awaited<ReturnType<typeof openPage>>
const skip = !browser && 'o navegador da animação não está instalado'
if (browser) {
  page = await openPage('sceneEditor.tsx')
  after(() => page.close())
  await page.open()
}

type Layer = { id: string; element: { id: string }; startFrame: number; endFrame: number; z: number; props: Record<string, unknown> }
type Scene = { kind: string; template?: { id: string; version: number }; props?: Record<string, unknown>; layers?: Layer[] }
const layer = (n: number) => ({ id: `b0000000-0000-4000-8000-00000000000${n}`, element: { id: 'basic.text', version: 1 }, startFrame: 0, endFrame: 90, z: n, props: { text: `Texto ${n}`, x: 540, y: 960 } })
const scene = (more: object = {}) => ({ id: 'a0000000-0000-4000-8000-000000000001', name: 'Abertura', kind: 'template', template: { id: 'basic.title-card', version: 1 }, timing: { durationFrames: 90 }, props: { title: 'Oceano' }, ...more })
const show = async (first: object, version = 2) => {
  await page.evaluate(`window.asked = []; window.show(${JSON.stringify({ version, scenes: [first] })})`)
  await page.settle()
}
const now = () => page.evaluate<Scene>('window.doc.scenes[0]')
const label = () => page.evaluate<string>('document.querySelector(".animation-scene-button .animation-muted").textContent')
const count = (selector: string) => page.evaluate<number>(`document.querySelectorAll(${JSON.stringify(selector)}).length`)
const button = (words: string) => `[...document.querySelectorAll(".animation-layers button")].find(item => item.textContent === ${JSON.stringify(words)})`
/** As the person does it: the option chosen, and the field told. */
const choose = async (select: string, value: string) => {
  await page.evaluate(`(() => { const field = ${select}; field.value = ${JSON.stringify(value)}; field.dispatchEvent(new Event('change', { bubbles: true })) })()`)
  await page.settle()
}
const template = 'document.querySelector("[data-pointer=\\"/scenes/0/template\\"]")'
const adding = '[...document.querySelectorAll(".animation-layers select")].at(-1)'

test('a scene of a template takes layers over it, and the last one leaves without a trace', { skip }, async () => {
  await show(scene())
  assert.doesNotMatch(await label(), /camada/)
  assert.equal(await count('.animation-layer'), 0)
  await choose(adding, 'basic.text@1')
  const { layers, props, kind } = await now()
  assert.deepEqual([kind, props, layers?.length, layers?.[0].element.id, layers?.[0].endFrame], ['template', { title: 'Oceano' }, 1, 'basic.text', 90])
  assert.match(await label(), / \+ 1 camada · /)
  await page.click(button('Remover camada'))
  assert.equal('layers' in await now(), false, 'an empty list would be an error')
})

test('the layers over a template are listed, counted and edited', { skip }, async () => {
  await show(scene({ layers: [layer(1), layer(2)] }))
  assert.match(await label(), / \+ 2 camadas · /)
  assert.equal(await count('.animation-layer'), 2)
  await page.click('document.querySelector("[aria-label=\\"Descer camada 1\\"]")')
  assert.deepEqual((await now()).layers?.map(({ z }) => z), [2, 1])
})

test('another template keeps the layers, and the question says so', { skip }, async () => {
  await show(scene({ layers: [layer(1), layer(2)] }))
  await choose(template, 'data-sound.metric@4')
  const after = await now()
  assert.deepEqual([after.template, after.layers], [{ id: 'data-sound.metric', version: 4 }, [layer(1), layer(2)]])
  assert.match((await page.evaluate<string[]>('window.asked'))[0], /2 camadas por cima continuam na cena/)
  assert.equal(await count('.animation-layer'), 2)
})

test('a layer that is written is on the screen, whatever the scene is', { skip }, async () => {
  // Changing the kind in the JSON keeps the layers: here they are the scene, and one has to stay.
  await show(scene({ kind: 'layers', template: undefined, props: undefined, layers: [layer(1)] }))
  assert.equal(await label().then(text => text.split(' · ')[0]), '1 camada')
  assert.equal(await page.evaluate(`${button('Remover camada')}.disabled`), true)
  // Version 1 has no layers over a template: they are shown to be taken out, and none is added.
  await show(scene({ layers: [layer(1)] }), 1)
  assert.equal(await count('.animation-layer'), 1)
  assert.equal(await page.evaluate('document.querySelector(".animation-layers").textContent.includes("Adicionar camada")'), false)
  await page.click(button('Remover camada'))
  assert.equal(await count('.animation-layers'), 0)
})
