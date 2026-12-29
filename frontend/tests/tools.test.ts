import assert from 'node:assert/strict'
import test from 'node:test'
import type { Operation } from '../src/sequence/base/sequenceAssembly.ts'
import type { ReviewMode } from '../src/sequence/base/sequenceReviewApi.ts'
import { adTools, areas, cutsTools, findTools, groups, reviewTools, toolOf, tools, toolsOf } from '../src/sequence/tools/tools.ts'
import type { Tool } from '../src/sequence/tools/tools.ts'
import { toolIcons } from '../src/sequence/tools/toolIcons.ts'

/** The rule of Edição: whatever it does has an icon, a name and a short phrase of what changes. The example is seen in toolCards.test.ts. */
const every: readonly Tool[] = tools
const ads: readonly Tool[] = adTools
const shown = [...every, ...ads, ...groups, ...areas]
/** Words of who writes the program. They have a place, the closed «Detalhes técnicos», and never in the name of a tool. */
const ofTheProgram = /\b(lotes?|quadros?|pts|qc|frames?|revis(ão|ões)|artefatos?|json|sha|overlay|manifesto|opera(ção|ções)|segmentos?|render\w*)\b/i

test('every tool has its icon, its name and what it does, in plain words', () => {
  for (const { id, name, phrase, icon } of shown) {
    assert.ok(name.trim() && phrase.trim(), `${id} está sem nome ou sem frase`)
    assert.ok(toolIcons[icon], `${id} usa o ícone «${icon}», que não existe`)
    assert.ok(name.length <= 28, `o nome de ${id} não cabe no cartão: ${name}`)
    assert.ok(phrase.length <= 72, `a frase de ${id} está comprida: ${phrase}`)
    // «Quadros» is what the person calls the pictures of the sheet of an ad, and the name asked for its tool.
    assert.doesNotMatch(`${name.replace(/^Quadros$/, '')} ${phrase}`, ofTheProgram, `${id} fala como o programa`)
  }
})

test('no two tools have the same id or the same name', () => {
  for (const field of ['id', 'name'] as const) for (const list of [every, ads]) {
    const values = list.map(tool => tool[field])
    assert.deepEqual(values.filter((value, index) => values.indexOf(value) !== index), [])
  }
  // One id leads to one tool, whatever is open.
  assert.deepEqual(ads.filter(ad => every.some(tool => tool.id === ad.id)), [])
})

test('nothing that the screen does is out of the list', () => {
  // The types make both lists complete: an operation or a check that is new does not compile here before it is given its tool.
  const operations: Record<Operation['op'], string> = {
    split: 'split-at', trim: 'trim', move: 'move', insert: 'insert', delete: 'delete-piece', 'add-track': 'add-track', route: 'route', fade: 'sound-fade', captions: 'captions',
    'put-caption': 'put-caption', 'layout-caption': 'layout-caption', 'delete-caption': 'delete-caption', 'word-captions': 'word-captions', 'finish-video': 'crop', zoom: 'zoom-in',
    'finish-audio': 'voice', 'finish-text': 'caption-style', 'mix-track': 'mix-track', 'put-broll': 'broll', 'delete-broll': 'broll', 'put-graphics': 'graphics', 'delete-graphics': 'graphics',
    'put-title': 'title', 'delete-title': 'delete-title', 'put-music': 'music', 'delete-music': 'music', 'fast-fade': 'fast-fade', 'grade-sequence': 'color-all', undo: 'undo', redo: 'redo',
  }
  for (const [op, id] of Object.entries(operations)) {
    const opens = toolOf(id)?.opens
    assert.ok(opens, `${op} não tem ferramenta`)
    if ('form' in opens) assert.equal(opens.form.op, op)
  }
  /** `null`: it has no fields of its own, and starts inside another one. */
  const checks: Record<ReviewMode, string | null> = {
    frame: 'frame', segment: 'segment', board: 'board', audio: 'audio', 'voice-comparison': 'voice-comparison', 'audio-recovery': 'audio-recovery', 'audio-level': 'audio-level',
    comparison: 'comparison', qc: 'qc', 'text-legibility': 'text-legibility', reframing: 'reframing', perception: 'pauses', export: 'export', 'pause-cut': null, 'color-source': null, 'mask-follow': null, 'person-mask': null,
  }
  for (const [mode, id] of Object.entries(checks)) if (id) {
    const opens = toolOf(id)?.opens
    assert.ok(opens && 'review' in opens && opens.review === mode, `${mode} não abre em ${id}`)
    assert.ok(reviewTools.some(tool => tool.id === id), `${id} não está na lista de Revisar`)
  }
})

test('every tool can be reached without the search', () => {
  const onTheBar = ['undo', 'redo', 'search']
  const seen = new Set([...groups.flatMap(group => toolsOf(group.id)), ...reviewTools, ...cutsTools].map(tool => tool.id))
  assert.deepEqual(every.filter(tool => !seen.has(tool.id) && !onTheBar.includes(tool.id)).map(tool => tool.id), [])
  for (const group of groups) assert.ok(toolsOf(group.id).length, `${group.name} está sem ferramentas`)
})

test('the search takes any word about the tool, with or without accents', () => {
  const first = (typed: string) => findTools(typed)[0]?.id
  assert.equal(first('dividir'), 'split')
  assert.equal(first('MUSICA'), 'music')
  assert.ok(findTools('transicao').some(tool => tool.id === 'dissolve'))
  assert.ok(findTools('silêncio').some(tool => tool.id === 'pauses'))
  assert.ok(findTools('mp4 baixar').some(tool => tool.id === 'export'))
  assert.equal(findTools('').length, every.length)
  assert.deepEqual(findTools('xyzxyz'), [])
})

test('the search of an ad only finds the tools of an ad, and the one of a project never does', () => {
  const found = (typed: string, among?: readonly Tool[]) => findTools(typed, among).map(tool => tool.id)
  assert.deepEqual([found('legenda', ads), found('licença', ads), found('folha', ads), found('cores', ads)], [['escuta'], ['trilha'], ['previa'], ['resumo']])
  assert.deepEqual(found('', ads), ads.map(tool => tool.id))
  assert.ok(!found('').some(id => ads.some(ad => ad.id === id)))
})
