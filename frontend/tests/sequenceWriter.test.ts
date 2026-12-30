import assert from 'node:assert/strict'
import test from 'node:test'
import type { Operation, RevisionInfo, SequenceDocument, SequenceRevision } from '../src/sequence/base/sequenceAssembly.ts'
import { mostOperations } from '../src/sequence/base/sequenceAssembly.ts'
import { projectOperations } from '../src/sequence/base/projectOperations.ts'
import { undoTargets } from '../src/sequence/base/sequenceUndo.ts'
import { SequenceWriter } from '../src/sequence/changes/sequenceWriter.ts'
import type { Asked, Problem } from '../src/sequence/changes/sequenceWriter.ts'

// What waits, what is on its way and what the screen shows meanwhile, against a server that answers when the test lets it.
const track = (id: string, unit: 'frame' | 'sample') => ({ id, kind: id, unit, items: [{ id: `a:${id}`, segmentId: 'a', start: 0, end: unit === 'frame' ? 900 : 1440000, source: null }] })
const first = {
  schema: 'clipforge.sequence-document', version: 2, durationFrames: 900, audioSampleRate: 48000, tracks: [track('video', 'frame'), track('audio', 'sample')],
  segments: [{ id: 'a', label: 'a', startFrame: 0, endFrame: 900, sourceStartSeconds: 0, sourceEndSeconds: 30, editRevisionId: null, clipId: null, transcript: null }],
  assembly: { durationFrames: 900, tracks: [], segments: [{ input: { id: 'a', label: 'a', captions: [] }, startFrame: 0, video: { trackId: 'video', fade: null }, audio: { trackId: 'audio', fade: null }, captionsEnabled: true }] },
} as unknown as SequenceDocument
const split = (atFrame: number, segmentId = 'a', newSegmentId = `at${atFrame}`): Operation => ({ op: 'split', segmentId, newSegmentId, atFrame })
const cuts = (document: SequenceDocument) => document.segments.map(segment => segment.startFrame)

function desk() {
  const versions = [{ info: { id: 'r1', number: 1, name: 'Primeira', parentRevisionId: null, restoredFromRevisionId: null, createdAt: '' } as RevisionInfo, document: first }]
  const asked: { action: string; request: Asked }[] = []
  const said: string[] = []
  const answered = new Map<string, SequenceRevision>()
  let refuse: ((operations: Operation[]) => string | undefined) | undefined, lose: 'request' | 'answer' | undefined
  let held: (() => void)[] | null = null
  const history = () => versions.map(({ info }) => info).reverse()
  const server = {
    async ask(action: 'preview' | 'apply', request: Asked) {
      asked.push({ action, request })
      if (held) await new Promise<void>(go => held!.push(go))
      const offline: { problem: Problem } = { problem: { message: 'O ClipForge não respondeu.', refusal: false } }
      if (lose === 'request') { lose = undefined; return offline }
      const before = answered.get(request.requestId)
      if (before) return { result: { ...before, diff: {} } as never }
      const current = versions.at(-1)!
      if (request.expectedCurrentRevisionId !== current.info.id) return { problem: { message: 'A montagem mudou em outro lugar.', refusal: true } }
      const why = refuse?.(request.operations)
      if (why) return { problem: { message: why, refusal: true } }
      const [{ op }] = request.operations
      const back = op === 'undo' || op === 'redo' ? undoTargets(history(), current.info.id)[op] : undefined
      const document = back ? versions.find(({ info }) => info.id === back.id)!.document : projectOperations(current.document, request.operations)
      if (action === 'preview') return { result: { revision: null, document, diff: {} } as never }
      const info = { id: `r${versions.length + 1}`, number: versions.length + 1, name: request.name, parentRevisionId: current.info.id, restoredFromRevisionId: back?.id ?? null, createdAt: '' } as RevisionInfo
      versions.push({ info, document })
      answered.set(request.requestId, { revision: info, document })
      if (lose === 'answer') { lose = undefined; return offline }
      return { result: { revision: info, document, diff: {} } as never }
    },
    read: async (id: string) => versions.find(({ info }) => info.id === id)?.document ?? null,
  }
  const open = () => {
    const { info, document } = versions.at(-1)!
    return new SequenceWriter({ revision: info, document }, history(), server, {
      onWritten: (revision, how) => said.push(`${how} ${revision.id}`), onActivity: (kind, command) => said.push(`${kind} ${command}`), nameOf: changes => changes[0].name ?? changes[0].steps[0].op })
  }
  const writer = open()
  return {
    writer, versions, asked, said, open, history,
    refuse: (rule: typeof refuse) => { refuse = rule }, lose: (what: typeof lose) => { lose = what },
    hold: () => { held = [] },
    letGo: async () => { const waiting = held ?? []; held = null; waiting.forEach(go => go()); await quiet() },
    names: () => versions.map(({ info }) => info.name),
  }
}
const quiet = () => new Promise(resolve => setTimeout(resolve, 2))

test('a gesture is on the screen before the answer, and is one version with its name', async () => {
  const { writer, versions, hold, letGo, said, names } = desk()
  hold()
  assert.equal(writer.gesture('Dividir · trecho 1', [split(300)]), true)
  assert.deepEqual(cuts(writer.read().draft), [0, 300])
  assert.equal(writer.read().shown.name, 'Dividir · trecho 1')
  assert.equal(writer.read().saving, true)
  assert.equal(versions.length, 1)
  await letGo()
  assert.deepEqual(names(), ['Primeira', 'Dividir · trecho 1'])
  assert.deepEqual([writer.read().saving, writer.read().saved.revision.id, cuts(writer.read().draft)], [false, 'r2', [0, 300]])
  assert.deepEqual(said, ['command split', 'gesture r2'])
})

test('what the screen cannot work out alone is on it as the server said, and what comes next is asked over all that is on its way', async () => {
  const { writer, versions, hold, letGo } = desk()
  const louder: Operation = { op: 'mix-track', trackId: 'audio', settings: { gain: 4, pan: 0, muted: false } }
  const told = { ...first, assembly: { ...first.assembly!, tracks: [{ id: 'audio', kind: 'audio', name: 'Fala', mix: louder.settings! }] } } as SequenceDocument
  assert.deepEqual(writer.read().coming, [])
  hold()
  assert.ok(writer.gesture('Volume da faixa', [louder], told))
  assert.equal(writer.read().draft, told)
  assert.ok(writer.gesture('Dividir', [split(300)]))
  // The next gesture is made over what the server said, and does not take it back.
  assert.deepEqual([cuts(writer.read().draft), writer.read().draft.assembly!.tracks[0].mix?.gain], [[0, 300], 4])
  assert.deepEqual(writer.read().coming, [louder, split(300)])
  writer.undo()
  assert.equal(writer.read().coming, null)
  await letGo()
  assert.deepEqual([versions.length, writer.read().coming], [4, []])
})

test('quick gestures go one after the other, each over the answer of the one before', async () => {
  const { writer, asked, hold, letGo, names } = desk()
  hold()
  for (const frame of [600, 400, 200]) assert.ok(writer.gesture(`em ${frame}`, [split(frame)]))
  assert.deepEqual(cuts(writer.read().draft), [0, 200, 400, 600])
  assert.equal(asked.length, 1)
  await letGo()
  assert.deepEqual(asked.map(({ action, request }) => [action, request.expectedCurrentRevisionId, request.name]), [['apply', 'r1', 'em 600'], ['apply', 'r2', 'em 400'], ['apply', 'r3', 'em 200']])
  assert.deepEqual(names(), ['Primeira', 'em 600', 'em 400', 'em 200'])
})

test('a refused gesture puts the screen back on what is saved, with why, and takes along what was made over it', async () => {
  const { writer, refuse, versions, said } = desk()
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? 'Este trecho é curto demais.' : undefined)
  for (const frame of [600, 400, 200]) writer.gesture(`em ${frame}`, [split(frame)])
  await quiet()
  const { failure, draft, saving } = writer.read()
  assert.deepEqual([failure?.lost, failure?.message, failure?.again, saving], ['em 400', 'Este trecho é curto demais.', null, false])
  assert.deepEqual(cuts(draft), [0, 600])
  assert.equal(versions.length, 2)
  assert.ok(said.includes('refusal apply-batch'))
  // The next gesture is a new start.
  assert.ok(writer.gesture('em 300', [split(300)]))
  await quiet()
  assert.deepEqual([writer.read().failure, cuts(writer.read().draft)], [null, [0, 300, 600]])
})

test('a gesture that does not reach the server stays, and «Tentar de novo» saves it once', async () => {
  for (const what of ['request', 'answer'] as const) {
    const { writer, lose, names } = desk()
    lose(what)
    writer.gesture('em 300', [split(300)])
    writer.gesture('em 600', [split(600, 'at300')])
    await quiet()
    assert.deepEqual([writer.read().stalled, writer.read().failure?.message, cuts(writer.read().draft)], [true, 'O ClipForge não respondeu.', [0, 300, 600]], what)
    writer.again()
    await quiet()
    assert.deepEqual([writer.read().stalled, names()], [false, ['Primeira', 'em 300', 'em 600']], what)
  }
})

test('«Aplicar» whose answer was lost is asked again as it was, and what was done meanwhile comes after', async () => {
  for (const [when, what] of [['while it worked', 'answer'], ['after it failed', 'answer'], ['after it failed', 'request']] as const) {
    const { writer, asked, lose, names, hold, letGo } = desk()
    const gesture = () => assert.ok(writer.gesture('em 600', [split(600, 'at300')]))
    writer.add([split(300)], 'formulário')
    await quiet()
    lose(what)
    hold()
    writer.apply()
    if (when === 'while it worked') gesture()
    await letGo()
    assert.deepEqual([writer.read().failure?.again, names()], ['apply', what === 'answer' ? ['Primeira', 'formulário'] : ['Primeira']], when)
    if (when === 'while it worked') writer.again()
    else gesture()
    await quiet()
    assert.deepEqual([writer.read().failure, names(), cuts(writer.read().draft)], [null, ['Primeira', 'formulário', 'em 600'], [0, 300, 600]], when)
    const [one, other] = asked.filter(({ action }) => action === 'apply').map(({ request }) => request)
    assert.deepEqual(one, other, when)
  }
})

test('a form filled in after the answer of «Aplicar» was lost still waits, and without what was sent nothing is asked again', async () => {
  const { writer, asked, lose, names } = desk()
  writer.add([split(300)], 'formulário')
  await quiet()
  lose('answer')
  writer.apply()
  await quiet()
  writer.add([split(600, 'at300')], 'outro')
  await quiet()
  assert.deepEqual([names(), writer.read().list.map(change => change.name), writer.read().applicable], [['Primeira', 'formulário'], ['outro'], true])
  lose('request')
  writer.apply()
  await quiet()
  const before = asked.length
  writer.undo()
  await quiet()
  assert.deepEqual([names(), writer.read().list.length, asked.length], [['Primeira', 'formulário'], 0, before])
  writer.redo()
  await quiet()
  assert.deepEqual([names(), writer.read().applicable], [['Primeira', 'formulário'], true])
  // On the way out, what came later goes too.
  lose('answer')
  writer.apply()
  await quiet()
  writer.add([split(150)], 'mais um')
  assert.equal(await writer.finish(), true)
  assert.deepEqual(names(), ['Primeira', 'formulário', 'outro', 'mais um'])
})

test('ten gestures, ten undos and ten redos come back to the same, also with the page opened again in the middle', async () => {
  const { writer, open, versions, hold, letGo } = desk()
  for (let index = 1; index <= 10; index++) writer.gesture(`g${index}`, [split(900 - 50 * index)])
  await quiet()
  const done = writer.read().draft
  // As fast as the keys go: none of them waits for the one before.
  hold()
  for (let index = 1; index <= 10; index++) { writer.undo(); assert.equal(writer.read().draft.segments.length, 11 - index) }
  await letGo()
  assert.deepEqual([writer.read().undo, writer.read().redo, writer.read().saved.revision.name], [false, true, 'Primeira'])
  let now = open()
  for (let index = 1; index <= 10; index++) {
    now.redo()
    await quiet()
    if (index === 5) now = open()
  }
  assert.deepEqual(now.read().draft, done)
  assert.deepEqual([now.read().redo, versions.length], [false, 31])
  assert.equal(now.read().saved.revision.name, 'g10')
})

test('what undo brings back is not known yet: no gesture starts from it until it is', async () => {
  const { writer, open } = desk()
  for (const frame of [600, 400, 200]) writer.gesture(`em ${frame}`, [split(frame)])
  await quiet()
  const now = open()
  now.undo()
  now.undo()
  assert.equal(now.gesture('em 100', [split(100)]), false)
  await quiet()
  assert.deepEqual([now.read().ready, cuts(now.read().draft)], [true, [0, 600]])
  assert.ok(now.gesture('em 100', [split(100)]))
})

test('while a form waits, a gesture joins the list in order, and «Aplicar» saves both in one version', async () => {
  const { writer, asked, names } = desk()
  assert.ok(writer.add([split(600)]))
  await quiet()
  assert.ok(writer.gesture('em 300', [split(300)]))
  assert.deepEqual(cuts(writer.read().draft), [0, 300, 600])
  await quiet()
  assert.deepEqual(asked.map(({ action, request }) => [action, request.operations.length]), [['preview', 1], ['preview', 2]])
  assert.deepEqual(writer.read().list.map(change => change.name), [undefined, 'em 300'])
  assert.ok(writer.read().applicable)
  writer.rename('Os dois')
  writer.apply()
  await quiet()
  assert.deepEqual([names(), writer.read().list.length], [['Primeira', 'Os dois'], 0])
})

test('a gesture made while «Aplicar» works is not lost: it is the version after', async () => {
  const { writer, hold, letGo, names } = desk()
  writer.add([split(600)])
  await quiet()
  writer.rename('Formulário')
  hold()
  writer.apply()
  assert.equal(writer.add([split(100)]), false)
  assert.ok(writer.gesture('em 300', [split(300)]))
  await letGo()
  assert.deepEqual([names(), cuts(writer.read().draft)], [['Primeira', 'Formulário', 'em 300'], [0, 300, 600]])
})

test('among several quick changes on the list, only the one that the server refuses is blamed', async () => {
  const { writer, refuse, hold, letGo } = desk()
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? 'Não cabe.' : undefined)
  writer.add([split(600)])
  await quiet()
  hold()
  for (const frame of [500, 400, 300]) writer.gesture(`em ${frame}`, [split(frame)])
  await letGo()
  const { list, refused, failure, draft } = writer.read()
  assert.deepEqual(list.map(change => change.name), [undefined, 'em 500', 'em 400'])
  assert.deepEqual([list.find(change => change.id === refused)?.name, failure?.message], ['em 400', 'Não cabe.'])
  assert.deepEqual(cuts(draft), [0, 500, 600])
})

test('a change undone before its answer does not come back when the next one is refused', async () => {
  const { writer, refuse, hold, letGo } = desk()
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? 'Não cabe.' : undefined)
  hold()
  writer.add([split(600)], 'A')
  writer.undo()
  await letGo()
  assert.deepEqual(cuts(writer.read().draft), [0])
  writer.add([split(400)], 'B')
  await quiet()
  const { list, refused, failure, draft } = writer.read()
  assert.deepEqual([list.map(change => change.name), list[0].id === refused, failure?.message], [['B'], true, 'Não cabe.'])
  assert.deepEqual(cuts(draft), [0])
})

test('what is taken from the middle does not stay on the screen when the rest is refused, which is the fault of nobody and can be tried again', async () => {
  const { writer, refuse } = desk()
  writer.add([split(600)], 'A')
  await quiet()
  writer.add([split(700, 'at600')], 'B')
  await quiet()
  refuse(() => 'Falta o trecho.')
  writer.remove(writer.read().list[0].id)
  await quiet()
  const { refused, failure, draft } = writer.read()
  assert.deepEqual([failure?.message, cuts(draft)], ['Falta o trecho.', [0]])
  assert.deepEqual([refused, failure?.again], ['', 'preview'])
  // The next form does not take the place of the one before, as it would of a refused one.
  assert.equal(writer.add([split(300)], 'C'), true)
  assert.deepEqual(writer.read().list.map(change => change.name), ['B', 'C'])
})

test('a gesture after a refused form is saved, and the form stays there with why', async () => {
  const { writer, refuse, names } = desk()
  const why = 'Não cabe.'
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? why : undefined)
  writer.add([split(400)], 'Formulário')
  await quiet()
  const form = writer.read().list[0].id
  const stays = () => { const { list, refused, failure } = writer.read(); return [list.map(change => change.id), refused, failure?.message] }
  assert.deepEqual(stays(), [[form], form, why])
  assert.ok(writer.gesture('em 600', [split(600)]))
  await quiet()
  assert.deepEqual([names(), cuts(writer.read().draft), stays()], [['Primeira', 'em 600'], [0, 600], [[form], form, why]])
  // What was done last is what «Desfazer» takes back.
  writer.undo()
  await quiet()
  assert.deepEqual([cuts(writer.read().draft), stays()], [[0], [[form], form, why]])
  writer.undo()
  assert.deepEqual([writer.read().list, writer.read().failure], [[], null])
})

test('a gesture made while the form was on its way goes on without it, and one that was made over it says that it was not done', async () => {
  const { writer, refuse, hold, letGo, names } = desk()
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? 'Não cabe.' : operations.some(step => 'segmentId' in step && step.segmentId === 'at400') ? 'Este trecho não existe.' : undefined)
  hold()
  writer.add([split(400)], 'Formulário')
  writer.gesture('em 200', [split(200)])
  writer.gesture('em 600', [split(600, 'at400')])
  await letGo()
  const { list, refused, refusal, failure, draft } = writer.read()
  assert.deepEqual([names(), cuts(draft)], [['Primeira', 'em 200'], [0, 200]])
  assert.deepEqual([list.map(change => change.name), list[0].id === refused, refusal?.message], [['Formulário'], true, 'Não cabe.'])
  assert.deepEqual([failure?.lost, failure?.message], ['em 600', 'Este trecho não existe.'])
})

test('with another form waiting, the gesture joins it, and the refused one stays with why', async () => {
  const { writer, refuse, names } = desk()
  refuse(operations => operations.some(step => step.op === 'split' && step.atFrame === 400) ? 'Não cabe.' : undefined)
  writer.add([split(600)], 'Aceito')
  await quiet()
  writer.add([split(400)], 'Recusado')
  await quiet()
  writer.gesture('em 200', [split(200)])
  await quiet()
  const { list, refused, failure, draft, applicable } = writer.read()
  assert.deepEqual([list.map(change => change.name), list[1].id === refused, failure?.message, applicable], [['Aceito', 'Recusado', 'em 200'], true, 'Não cabe.', false])
  assert.deepEqual(cuts(draft), [0, 200, 600])
  writer.remove(refused)
  await quiet()
  assert.ok(writer.read().applicable)
  writer.apply()
  await quiet()
  assert.deepEqual([names().length, cuts(writer.read().draft)], [2, [0, 200, 600]])
})

test('a version that somebody else saved is not written over', async () => {
  const { writer, versions } = desk()
  versions.push({ info: { ...versions[0].info, id: 'r2', number: 2, name: 'De fora' }, document: first })
  writer.gesture('em 300', [split(300)])
  await quiet()
  assert.deepEqual([versions.length, writer.read().failure?.message, writer.read().draft.segments.length], [2, 'A montagem mudou em outro lugar.', 1])
})

test('a version takes so many operations, and a gesture that needs more is not taken', () => {
  const { writer } = desk()
  const many = Array.from({ length: mostOperations + 1 }, (_, index) => split(index + 1))
  assert.equal(writer.gesture('demais', many), false)
  assert.ok(writer.add(many.slice(0, mostOperations)))
  assert.equal(writer.read().room, 0)
  assert.equal(writer.gesture('mais um', [split(700)]), false)
})

test('leaving saves what is on its way, and giving up leaves nothing', async () => {
  const { writer, lose, names } = desk()
  lose('request')
  writer.gesture('em 300', [split(300)])
  await quiet()
  assert.equal(writer.clean, false)
  assert.equal(await writer.finish(), true)
  assert.deepEqual(names(), ['Primeira', 'em 300'])
  lose('request')
  writer.gesture('em 600', [split(600, 'at300')])
  await quiet()
  writer.discard()
  assert.deepEqual([writer.clean, cuts(writer.read().draft), names().length], [true, [0, 300], 2])
})

/** The arrows carry the piece: each step says the whole way from where it was. */
const carry = (writer: SequenceWriter, atFrame: number, run = 'seta') => writer.gesture('Mover', atFrame ? [{ op: 'move', segmentId: 'a', atFrame }] : [], undefined, undefined, run)

test('a gesture that grows is on the screen at each step, and is one version when the hand rests, that one «Desfazer» takes back', async () => {
  const { writer, asked, names } = desk()
  for (const frame of [30, 60, 90]) { assert.ok(carry(writer, frame)); assert.deepEqual(cuts(writer.read().draft), [frame]) }
  await quiet()
  assert.deepEqual([asked.length, writer.read().running, writer.clean], [0, 'seta', false])
  writer.settle()
  assert.equal(writer.read().running, null)
  await quiet()
  assert.deepEqual(asked.map(({ request }) => request.operations), [[{ op: 'move', segmentId: 'a', atFrame: 90 }]])
  writer.undo()
  await quiet()
  assert.deepEqual([names(), cuts(writer.read().draft)], [['Primeira', 'Mover', 'Primeira'], [0]])
  // Back where it began, nothing was done.
  carry(writer, 30)
  carry(writer, 0)
  writer.settle()
  await quiet()
  assert.deepEqual([names().length, writer.clean], [3, true])
})

test('what is done after a gesture that grows comes after it, and leaving takes it along', async () => {
  const acts: Record<string, (writer: SequenceWriter) => unknown> = {
    outro: writer => writer.gesture('Dividir', [split(300)]), desfazer: writer => writer.undo(), painel: writer => writer.save([split(300)]), sair: writer => writer.finish(),
    seta: writer => carry(writer, 45, 'de novo') && writer.settle(),
  }
  const after: Record<string, string[]> = { outro: ['Dividir'], desfazer: ['Primeira'], painel: ['split'], sair: [], seta: ['Mover'] }
  for (const [name, act] of Object.entries(acts)) {
    const { writer, names } = desk()
    carry(writer, 30)
    act(writer)
    await quiet()
    assert.deepEqual([names(), writer.clean], [['Primeira', 'Mover', ...after[name]], true], name)
  }
  // With a form waiting it is one change of the list, that waits for «Aplicar» as the others.
  const { writer, asked, names } = desk()
  writer.add([split(600)], 'Formulário')
  await quiet()
  for (const frame of [30, 60]) carry(writer, frame)
  await quiet()
  assert.deepEqual([writer.read().list.map(({ name }) => name), cuts(writer.read().draft), asked.length], [['Formulário', 'Mover'], [60, 600], 1])
  writer.apply()
  await quiet()
  await quiet()
  assert.deepEqual([names().length, cuts(writer.read().draft)], [2, [60, 600]])
})

test('a refusal of what came before takes the gesture that was growing, and the next step is another one', async () => {
  const { writer, refuse, hold, letGo, names } = desk()
  refuse(operations => operations.some(step => step.op === 'split') ? 'Não cabe.' : undefined)
  hold()
  writer.gesture('Dividir', [split(300)])
  carry(writer, 30)
  await letGo()
  assert.deepEqual([writer.read().failure?.lost, writer.read().running, cuts(writer.read().draft)], ['Dividir', null, [0]])
  carry(writer, 60)
  writer.settle()
  await quiet()
  assert.deepEqual(names(), ['Primeira', 'Mover'])
})

/** A control that was let go, and what its form was told. */
function letGoOf(writer: SequenceWriter, name: string, steps: Operation[], shows = true) {
  const told: (string | null)[] = []
  assert.equal(writer.gesture(name, steps, undefined, problem => { told.push(problem?.message ?? null); return shows }), true)
  return told
}

test('a control counts from the moment it is let go: it holds the page, and «Desfazer» is about it', async () => {
  const { writer, asked, hold, letGo, names, history } = desk()
  writer.gesture('Antes', [split(300)])
  await quiet()
  hold()
  const told = letGoOf(writer, 'Tamanho', [split(600, 'at300')])
  const { saving, unsaved, uncertain, trying } = writer.read()
  assert.deepEqual([saving, unsaved, uncertain, trying, writer.clean], [true, 1, true, true, false])
  writer.undo()
  assert.equal(writer.read().trying, false)
  await letGo()
  assert.deepEqual(told, [null])
  assert.deepEqual(names(), ['Primeira', 'Antes', 'Tamanho', 'Antes'])
  assert.equal(history()[0].restoredFromRevisionId, 'r2')
  assert.deepEqual(asked.map(({ action }) => action), ['apply', 'preview', 'apply', 'apply'])
  assert.deepEqual(cuts(writer.read().draft), [0, 300])
})

test('a control that the server refuses goes away with its own «Desfazer», and what came after it stays', async () => {
  const { writer, refuse, hold, letGo, names } = desk()
  writer.gesture('Antes', [split(300)])
  await quiet()
  refuse(steps => steps.some(step => step.op === 'split' && step.atFrame === 600) ? 'Assim não dá.' : undefined)
  hold()
  const told = letGoOf(writer, 'Tamanho', [split(600)])
  writer.undo()
  letGoOf(writer, 'Volume', [split(700, 'at300')])
  await letGo()
  // The form says why, and whoever is on the way out has to know that there is something to read.
  assert.deepEqual([told, names(), writer.read().failure, writer.read().misses], [['Assim não dá.'], ['Primeira', 'Antes', 'Volume'], null, 1])
})

test('a control that changes nothing is no version, and one whose form is gone says why it was not done', async () => {
  const { writer, refuse, names } = desk()
  const nothing = letGoOf(writer, 'Igual', [{ op: 'mix-track', trackId: 'audio', settings: null }])
  await quiet()
  assert.deepEqual([nothing, names(), writer.clean], [[null], ['Primeira'], true])
  // Neither has the «Desfazer» made before the answer anything to take back.
  writer.gesture('Antes', [split(300)])
  await quiet()
  letGoOf(writer, 'Igual', [{ op: 'mix-track', trackId: 'audio', settings: null }])
  writer.undo()
  await quiet()
  assert.deepEqual([names(), cuts(writer.read().draft)], [['Primeira', 'Antes'], [0, 300]])
  refuse(() => 'Assim não dá.')
  letGoOf(writer, 'Tamanho', [split(600)], false)
  await quiet()
  assert.deepEqual([writer.read().failure?.lost, writer.read().failure?.message, names().length], ['Tamanho', 'Assim não dá.', 2])
})

test('without the network a control waits as any gesture, and leaving does not go while it was not saved', async () => {
  const { writer, lose, refuse, names } = desk()
  lose('request')
  const told = letGoOf(writer, 'Tamanho', [split(600)], false)
  await quiet()
  assert.deepEqual([told, writer.read().stalled, writer.clean], [[], true, false])
  refuse(() => 'Assim não dá.')
  assert.equal(await writer.finish(), false)
  assert.equal(writer.read().failure?.lost, 'Tamanho')
  refuse(undefined)
  letGoOf(writer, 'Tamanho', [split(500)])
  assert.equal(await writer.finish(), true)
  assert.deepEqual(names(), ['Primeira', 'Tamanho'])
})

test('while a form waits, a control joins the list at once: undone first, refused alone, and nothing of it when it changes nothing', async () => {
  const { writer, refuse, hold, letGo } = desk()
  const list = () => writer.read().list.map(({ name }) => name)
  writer.add([split(300)], 'Formulário')
  await quiet()
  hold()
  letGoOf(writer, 'Tamanho', [split(600, 'at300')])
  assert.deepEqual([list(), writer.read().applicable, writer.read().uncertain], [['Formulário', 'Tamanho'], false, true])
  writer.undo()
  assert.deepEqual(list(), ['Formulário'])
  await letGo()
  refuse(steps => steps.length > 1 ? 'Assim não dá.' : undefined)
  const told = letGoOf(writer, 'Volume', [split(700, 'at300')])
  await quiet()
  assert.deepEqual([told, list(), writer.read().failure, writer.read().applicable], [['Assim não dá.'], ['Formulário'], null, true])
  refuse(undefined)
  const nothing = letGoOf(writer, 'Igual', [{ op: 'mix-track', trackId: 'audio', settings: null }])
  await quiet()
  assert.deepEqual([nothing, list(), writer.read().applicable, writer.read().misses], [[null], ['Formulário'], true, 1])
  const taken = letGoOf(writer, 'Tamanho', [split(600, 'at300')])
  await quiet()
  assert.deepEqual([taken, list(), writer.read().uncertain, writer.read().applicable], [[null], ['Formulário', 'Tamanho'], false, true])
})
