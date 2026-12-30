import { projectOperations } from '../base/projectOperations.ts'
import { mostOperations } from '../base/sequenceAssembly.ts'
import type { AssemblyResult, Operation, RevisionInfo, SequenceDocument, SequenceRevision } from '../base/sequenceAssembly'
import type { Hold } from '../base/sequenceReviewApi'
import { undoTargets } from '../base/sequenceUndo.ts'
import { fits, sameChanges, stepsOf } from './waitingChanges.ts'
import type { Change, Problem, Trial } from './waitingChanges'

export type { Problem } from './waitingChanges'
export type Asked = { requestId: string; expectedCurrentRevisionId: string; name: string; operations: Operation[] }
/** What a look at the changes found, and the request that asked for it, with which the pictures of them are made. */
export type Preview = { result: AssemblyResult; asked: Asked }

export type Server = {
  ask: (action: 'preview' | 'apply', asked: Asked) => Promise<{ result: AssemblyResult } | { problem: Problem }>
  /** A version saved before, to show at once what undo and redo bring back. */
  read: (id: string) => Promise<SequenceDocument | null>
}
/** `apply`: the person saved the changes that waited. `gesture`: the timeline already shows it, and nothing has to be said. `leaving`: the person is on the way out. */
export type Written = 'gesture' | 'apply' | 'leaving'
export type Listener = {
  onWritten: (revision: RevisionInfo, how: Written) => void
  onActivity: (kind: 'command' | 'refusal', command: string, revisionId: string) => void
  /** The name of a version, from what was done to make it and the name that the one before had. */
  nameOf: (changes: Change[], document: SequenceDocument, before?: string) => string
}

/**
 * One version still to be written. `panel`: another panel waits for the answer, and says itself what went wrong. `document`: how the server said that it
 * comes out, for what the screen cannot work out alone. `trial`: as in Change.
 */
type Save = { id: string; op: 'gesture' | 'undo' | 'redo' | 'panel'; name: string; steps: Operation[]; document?: SequenceDocument; trial?: Trial; answer?: (problem: Problem | null) => void }
type Again = 'preview' | 'apply' | 'save'
type Failure = Problem & {
  /** What did not reach the server, so it can be tried once more. */
  again: Again | null
  /** The gesture that was taken back. */
  lost?: string
}

type Core = {
  /** The last version that the server has. Everything below is on top of it, in this order. */
  saved: SequenceRevision
  /** Every version, the newest first. */
  history: RevisionInfo[]
  /** Gestures, undos and redos that go to the server one by one. */
  saves: Save[]
  /** What waits for «Aplicar». While something is here a gesture comes here too, or it would be saved before what was done first. */
  list: Change[]
  /** The last list that the server took, which says whose fault a refusal is. */
  taken: Change[]
  /**
   * The change that the server did not take, and why. The next form takes its place, so correcting it does not leave the mistake behind. A gesture
   * is another subject: it goes on without it, and leaves it there.
   */
  refused: string
  refusal: Failure | null
  /** Gestures saved after the refusal, which are what «Desfazer» takes back first. */
  since: number
  /**
   * A gesture that may still grow: the arrows carry something while the key is held or touched again, and it is one version. `change`: which of the ones
   * above it is, always the last. It is on the screen as any other, and only goes to the server once `settle` says that the hand stopped.
   */
  run: { id: string; change: string } | null
  /** How many things that the person did ended up not done. Who is on the way out has to stay and see why. */
  misses: number
  /** What «Desfazer» took off the list, and on which version it was. */
  undone: { state: string; change: Change }[]
  typedName: string | null
  busy: 'preview' | 'apply' | 'save' | ''
  failure: Failure | null
}

/**
 * Writes the current version. There is one line of work, so the versions come out in the order in which the person worked, and each request is
 * made over the answer of the one before. The screen does not wait for it: `draft` already has what is on its way (docs/index.html#gravar-sem-etapa).
 */
export class SequenceWriter {
  private core: Core
  private snapshot: ReturnType<SequenceWriter['view']>
  private readonly listeners = new Set<() => void>()
  private readonly server: Server
  private listener: Listener
  /** Documents of versions, by id: undo and redo show them before the answer. */
  private readonly documents = new Map<string, SequenceDocument>()
  private readonly fetched = new Set<string>()
  /** What each list looked like, by the changes in it. */
  private readonly looks = new Map<string, Preview>()
  private last: Preview | null = null
  /** The same content sent again is the same request, so trying again never writes twice. */
  private latest: { content: string; requestId: string } | null = null
  private working = false
  private leaving = false
  private applying: Change[] | null = null
  /** A list that was sent and whose answer never came. The server may have written it, so nothing else can be asked before the same request is. */
  private unanswered: { changes: Change[]; asked: Asked } | null = null
  private wanted = false
  private oneByOne = false
  private open = true
  private readonly waiters: (() => void)[] = []

  constructor(saved: SequenceRevision, history: RevisionInfo[], server: Server, listener: Listener) {
    this.server = server
    this.listener = listener
    this.core = { saved, history, saves: [], list: [], taken: [], refused: '', refusal: null, since: 0, run: null, misses: 0, undone: [], typedName: null, busy: '', failure: null }
    this.documents.set(saved.revision.id, saved.document)
    this.snapshot = this.view()
  }

  readonly subscribe = (onChange: () => void) => { this.listeners.add(onChange); return () => { this.listeners.delete(onChange) } }
  readonly read = () => this.snapshot
  listen(listener: Listener) { this.listener = listener }
  /** The screen may leave and come back to the same one, and only the answers in between are lost. */
  start() { this.open = true; void this.work() }
  stop() { this.open = false }

  private update(change: Partial<Core>) {
    this.core = { ...this.core, ...change }
    this.snapshot = this.view()
    for (const listener of this.listeners) listener()
  }

  /** The version as it will be once everything on its way is saved. */
  private foresee() {
    const { saved, saves } = this.core
    let { history } = this.core
    let shown = saved.revision
    let document = saved.document
    // False while the document of a version that undo brings back has not been read yet.
    let known = true
    const coming = new Map<string, SequenceDocument>()
    for (const save of saves) {
      let restored: RevisionInfo | undefined
      if (save.op === 'undo' || save.op === 'redo') {
        restored = undoTargets(history, shown.id)[save.op]
        if (!restored) continue
        const before = coming.get(restored.id) ?? this.documents.get(restored.id)
        known = Boolean(before)
        document = before ?? document
      } else document = save.document ?? projectOperations(document, save.steps)
      shown = { id: localId(save.id), parentRevisionId: shown.id, number: (history[0]?.number ?? 0) + 1, name: restored?.name ?? save.name, restoredFromRevisionId: restored?.id ?? null }
      history = [shown, ...history]
      coming.set(shown.id, document)
    }
    return { shown, document, known, history }
  }

  view() {
    const { core } = this
    const { list, refused, refusal, since, busy, saves, saved, failure } = core
    const { shown, document, known, history } = this.foresee()
    const targets = undoTargets(history, shown.id)
    const kept = this.kept()
    let seen = kept.length
    while (seen > 0 && !this.looks.has(keyOf(kept.slice(0, seen)))) seen--
    const look = seen > 0 ? this.looks.get(keyOf(kept.slice(0, seen)))! : null
    // After a change is taken from the middle, the last answer stays on the screen until the next one.
    const preview = look ?? (kept.length ? this.last : null)
    const coming = look ? kept.slice(seen) : preview ? [] : kept
    const under = preview?.result.document ?? document
    const pendingForm = this.wanted && kept.slice(seen).some(change => !change.gesture)
    const state = stateOf(history, shown.id)
    const lastUndone = core.undone.at(-1)
    const idle = busy !== 'apply'
    const last = kept.at(-1) ?? saves.at(-1)
    const defaultName = this.defaultName(kept, document)
    return {
      saved, list, refused, busy, preview, document: under,
      failure: failure ?? refusal,
      /** Why the refused change was refused, while something else went wrong after it. */
      refusal: failure ? refusal : null,
      /** What the timeline shows. */
      draft: coming.length ? coming.at(-1)!.document ?? projectOperations(under, stepsOf(coming)) : under,
      /** Every operation between the saved version and what is on the screen, or null when an undo that is on its way is among them. */
      coming: saves.some(({ op }) => op === 'undo' || op === 'redo') ? null : [...saves.flatMap(({ steps }) => steps), ...stepsOf(kept)],
      /** The version that it is, or that it will be when what is on its way is saved. */
      shown,
      /** Whether a gesture can start from what is on the screen. */
      ready: known,
      /** Gestures, undos and redos that the server does not have yet. */
      unsaved: saves.length,
      /** Whether something on its way changes the finishing of a picture. The colour sends the whole of it, and would put the old one back. */
      finishing: saves.some(({ op, steps }) => op === 'undo' || op === 'redo' || steps.some(({ op }) => op === 'finish-video' || op === 'zoom' || op === 'grade-sequence')),
      /** Whether something on its way was not tried yet, and `draft` may not have what it does. */
      uncertain: saves.some(({ trial }) => trial) || kept.some(({ trial }) => trial),
      /** The same, of the last thing that was done. */
      trying: Boolean(last?.trial),
      misses: core.misses,
      saving: saves.length > 0, stalled: failure?.again === 'save',
      hold: this.hold(),
      name: core.typedName ?? defaultName,
      operations: stepsOf(kept),
      /** The changes that the forms have to add themselves to the version that they read. */
      batch: preview ? [] : stepsOf(kept),
      /** Operations that still fit. None while a form waits for its answer. */
      room: !idle || pendingForm ? 0 : mostOperations - stepsOf(kept).length,
      /** The run that the next step can still join, or null. */
      running: this.growing()?.id ?? null,
      /** Whether the server has already taken the list as it is, so that saving it does what the screen shows. */
      applicable: !busy && !saves.length && !refused && list.length > 0 && sameChanges(list, core.taken) && seen === list.length && Boolean((core.typedName ?? defaultName).trim()),
      undo: idle && ((list.length > 0 && !since) || Boolean(targets.undo)),
      redo: idle && (lastUndone?.state === state || (!kept.length && Boolean(targets.redo))),
      targets, state,
    }
  }

  private hold(): Hold {
    const { saves, list, busy, failure } = this.core
    if (saves.length && failure?.again === 'save') return { why: `O que você fez ainda não foi gravado. ${failure.message} Toque em «Tentar de novo» antes.`, waits: false }
    if (saves.length || busy === 'apply') return { why: 'Gravando o que você fez…', waits: true }
    if (list.length) return { why: 'Há mudanças que esperam. Aplique ou tire antes, para o resultado sair com elas.', waits: false }
    // The screen went back to what is saved, and the person may not have seen that yet.
    return failure?.lost ? { why: `«${failure.lost}» não foi feito, e o resultado sairia sem isso. Veja o aviso e toque em «Entendi».`, waits: false } : null
  }

  /** The list without the change that was refused. */
  private kept() { return this.core.list.filter(change => change.id !== this.core.refused) }

  private defaultName(list: Change[], document: SequenceDocument) {
    const { name } = this.core.saved.revision
    return list.length ? this.listener.nameOf(list, document, name) : name
  }

  /**
   * Saves a gesture at once, or puts it after the changes that wait. False when it cannot be taken now. `document`: what is on the screen with it. `trial`: nobody knows that yet.
   * `run`: it waits for `settle`, and the next one of the same run takes its place, with `steps` counted from where the run began. Without steps, the run is back there.
   */
  gesture(name: string, steps: Operation[], document?: SequenceDocument, trial?: Trial, run?: string) {
    if (steps.length > mostOperations || !this.snapshot.ready) return false
    if (run && this.growing()?.id === run) return this.grow(name, steps)
    if (!steps.length) return false
    this.settle()
    const { saves, refused, since } = this.core
    const id = crypto.randomUUID()
    const growing = run ? { id: run, change: id } : null
    // A form that was refused changes nothing, so there is nothing for the gesture to wait for.
    if (this.kept().length) return this.add(steps, name, true, document, trial, growing)
    this.update({ saves: [...saves, { id, op: 'gesture', name, steps, document, trial }], run: growing, undone: [], failure: null, since: refused ? since + 1 : 0 })
    void this.work()
    return true
  }

  /** The run, while its change is still here: a refusal of what came before takes it along. */
  private growing() {
    const { run, saves, list } = this.core
    return run && [...saves, ...list].some(({ id }) => id === run.change) ? run : null
  }
  private grow(name: string, steps: Operation[]) {
    const { run, saves, list, since } = this.core
    const mine = ({ id }: { id: string }) => id === run!.change
    const waits = list.some(mine)
    if (waits && !fits(this.kept().filter(change => !mine(change)), steps)) return false
    const next = <T extends Save | Change>(all: T[]) => all.flatMap(item => !mine(item) ? item : steps.length ? { ...item, name, steps } : [])
    if (!steps.length) this.core.run = null
    if (waits) this.relist(next(list), true)
    else {
      this.update({ saves: next(saves), since: steps.length ? since : Math.max(0, since - 1) })
      void this.work()
    }
    return true
  }
  /** The hand stopped, or went to something else: the run is a gesture like the others, and goes in its turn. */
  settle() {
    if (!this.core.run) return
    this.update({ run: null })
    void this.work()
  }

  /** Puts a change on the list. False when there is no room for it. */
  add(steps: Operation[], name?: string, gesture = false, document?: SequenceDocument, trial?: Trial, run: Core['run'] = null) {
    this.settle()
    const kept = this.kept()
    if ((!gesture && this.snapshot.room < 1) || !fits(kept, steps)) return false
    this.core.undone = []
    this.core.run = run
    this.relist([...gesture ? this.core.list : kept, { id: run?.change ?? crypto.randomUUID(), name, steps, ...(gesture && { gesture }), ...(document && { document }), ...(trial && { trial }) }], gesture)
    return true
  }
  remove(id: string) {
    this.settle()
    this.core.undone = []
    // What the others were seen with had this one in it.
    this.relist(this.core.list.filter(change => change.id !== id).map(change => change.document ? { ...change, document: undefined } : change))
  }

  /** `leaves`: what changed has nothing to do with the refused one, which stays as it is. Otherwise it is asked for again. */
  private relist(list: Change[], leaves = false) {
    const { refused, refusal } = this.core
    const stays = list.some(change => change.id === refused)
    const aside = leaves && stays
    const kept = aside ? list.filter(change => change.id !== refused) : list
    this.wanted = kept.length > 0
    this.oneByOne = false
    if (!kept.length) this.last = null
    this.update({ list, refused: aside ? refused : '', refusal: aside ? refusal : null, since: 0, failure: null, ...((!kept.length || (stays && !aside)) && { taken: [] }) })
    // Put back later, it waits for «Aplicar» as any other.
    if (!this.unsettled()) this.unanswered = null
    this.goOn()
    void this.work()
  }

  undo() {
    this.settle()
    const { list, undone, since } = this.core
    if (!this.snapshot.undo) return
    if (!list.length || since) { this.core.since = Math.max(0, since - 1); this.restore('undo'); return }
    this.core.undone = [...undone, { state: this.snapshot.state, change: list.at(-1)! }]
    this.relist(list.slice(0, -1), true)
  }
  redo() {
    this.settle()
    const { list, undone } = this.core
    if (!this.snapshot.redo) return
    const last = undone.at(-1)
    if (last?.state !== this.snapshot.state) { if (list.length) this.core.since++; this.restore('redo'); return }
    this.core.undone = undone.slice(0, -1)
    this.relist([...list, last.change], last.change.gesture)
  }
  private restore(op: 'undo' | 'redo') {
    this.update({ saves: [...this.core.saves, { id: crypto.randomUUID(), op, name: '', steps: [{ op }] }], failure: null })
    void this.work()
  }

  rename(typedName: string) { this.update({ typedName }) }
  apply() {
    this.settle()
    if (!this.core.list.length) return
    // On the way out everything is tried once more, the refused one too.
    if (this.core.refused) this.relist(this.core.list)
    this.applying = this.core.list
    this.wanted = !sameChanges(this.core.list, this.core.taken)
    this.update({ failure: null })
    void this.work()
  }
  /** Another panel writes its own operations at once. The answer is why it was not done. */
  save(steps: Operation[]) {
    this.settle()
    return new Promise<Problem | null>(answer => {
      const name = this.core.typedName ?? this.defaultName([{ id: '', steps }], this.core.saved.document)
      this.update({ saves: [...this.core.saves, { id: crypto.randomUUID(), op: 'panel', name, steps, answer }], undone: [], failure: null })
      void this.work()
    })
  }
  again() {
    this.settle()
    const again = this.core.failure?.again
    if (again === 'apply' && !this.unsettled()) this.applying = this.core.list
    if (again === 'preview') this.wanted = true
    this.update({ failure: null })
    void this.work()
  }
  /** Something that was still being prepared for a gesture came to nothing while the person was on the way out. */
  lose(name: string, message: string) {
    const { misses, failure } = this.core
    // What can be tried again says so, and cannot be put aside by this.
    this.update({ misses: misses + 1, failure: failure?.again ? failure : { message, refusal: false, overtaken: false, cause: null, again: null, lost: name } })
  }
  /** The person saw that a gesture was taken back. */
  dismiss() { if (this.core.failure?.lost) this.update({ failure: null }) }
  /** Gives up everything that is not saved. */
  discard() {
    this.applying = null
    this.unanswered = null
    this.wanted = false
    this.last = null
    this.update({ saves: [], list: [], taken: [], run: null, undone: [], refused: '', refusal: null, since: 0, failure: null })
  }
  /** Saves everything, for whoever is on the way out. False when something did not let it. */
  async finish() {
    this.leaving = true
    const settled = new Promise<void>(resolve => { this.waiters.push(resolve) })
    if (this.core.list.length) this.apply(); else this.again()
    await settled
    this.leaving = false
    // What was taken back meanwhile is not here any more, and the person has to know.
    return this.clean && !this.core.failure
  }
  /** Nothing of the person is only here. */
  get clean() { return !this.core.saves.length && !this.core.list.length }

  private async work() {
    if (this.working) return
    this.working = true
    let goes = true
    while (goes && this.open) {
      const { saves, list, taken, run } = this.core
      const sent = this.unsettled()
      if (sent) goes = await this.write(sent)
      // It comes last, so nothing that could go is behind it.
      else if (run && (saves[0] ?? this.kept().at(-1))?.id === run.change) break
      else if (saves.length) goes = await this.record(saves[0])
      else if (this.applying && sameChanges(list, taken)) goes = await this.write({ changes: this.applying, asked: this.request(this.snapshot.name, stepsOf(this.applying)) })
      else if (this.wanted && this.kept().length) goes = await this.look()
      else break
    }
    this.working = false
    this.applying = null
    this.waiters.splice(0).forEach(resolve => resolve())
    if (goes && this.open) this.readAhead()
  }

  /** One version. The answer says whether the work goes on. */
  private async record(save: Save) {
    if (save.trial) return this.tryOut(save, save.trial)
    const { saved, history } = this.core
    const target = save.op === 'undo' || save.op === 'redo' ? undoTargets(history, saved.revision.id)[save.op] : undefined
    if ((save.op === 'undo' || save.op === 'redo') && !target) { this.update({ saves: this.core.saves.slice(1) }); return true }
    this.update({ busy: 'save' })
    const { requestId } = save.op === 'panel' ? this.request(save.name, save.steps) : { requestId: save.id }
    // The version that comes back keeps its name too: it is the same one, and not one more.
    const answer = await this.server.ask('apply', { requestId, expectedCurrentRevisionId: saved.revision.id, name: target?.name ?? save.name, operations: save.steps })
    // Given up, or gone from the screen, while the server worked.
    if (!this.open || this.core.saves[0] !== save) { this.update({ busy: '' }); return this.open }
    if ('result' in answer) {
      this.listener.onActivity('command', save.op === 'gesture' ? mainOf(save.steps) : save.steps[0].op, saved.revision.id)
      this.written(answer.result, { saves: this.core.saves.slice(1) }, save.op === 'panel' ? 'apply' : 'gesture', save.id)
      save.answer?.(null)
      return true
    }
    const { problem } = answer
    if (problem.refusal) this.listener.onActivity('refusal', 'apply-batch', saved.revision.id)
    if (!problem.refusal && !save.answer) { this.update({ busy: '', failure: { ...problem, again: 'save' } }); return false }
    // What came after was made over what was refused, so all of it goes back.
    const { saves, since } = this.core
    // Except what has not been tried: it is asked over what is there now.
    this.update({ busy: '', saves: saves.slice(1).filter(({ trial }) => trial), misses: this.core.misses + 1, undone: [], since: Math.max(0, since - saves.filter(({ op }) => op === 'gesture').length), failure: save.answer ? null : { ...problem, again: null, lost: save.name || (save.op === 'undo' ? 'Desfazer' : 'Refazer') } })
    for (const { answer } of saves) answer?.(problem)
    return true
  }

  /** Asks whether a control that was let go can be saved, and how it comes out. It has been in the line since it was let go, so nothing passes ahead of it. */
  private async tryOut(save: Save, trial: Trial) {
    const { saved } = this.core
    this.update({ busy: 'save' })
    const answer = await this.server.ask('preview', { requestId: crypto.randomUUID(), expectedCurrentRevisionId: saved.revision.id, name: save.name, operations: save.steps })
    if (!this.open || this.core.saves[0] !== save) { this.update({ busy: '' }); return this.open }
    const rest = this.core.saves.slice(1)
    if ('result' in answer) {
      const { document } = answer.result
      // What was already so is no version, and the «Desfazer» made after it has nothing to take back.
      this.update(sameVideo(document, saved.document) ? { busy: '', saves: without(save, rest), since: Math.max(0, this.core.since - 1) }
        : { busy: '', saves: [{ ...save, document, trial: undefined }, ...rest] })
      trial(null, document)
      return true
    }
    const { problem } = answer
    if (!problem.refusal) { this.update({ busy: '', failure: { ...problem, again: 'save' } }); return false }
    this.listener.onActivity('refusal', 'preview-batch', saved.revision.id)
    const told = trial(problem, saved.document) && !problem.overtaken
    this.update({ busy: '', saves: without(save, rest), misses: this.core.misses + 1, since: Math.max(0, this.core.since - 1), failure: told ? null : { ...problem, again: null, lost: save.name } })
    return true
  }

  /** The list whose answer was lost, while everything of it is still there. */
  private unsettled() {
    const sent = this.unanswered
    return sent && sent.asked.expectedCurrentRevisionId === this.core.saved.revision.id &&
      sameChanges(this.core.list.slice(0, sent.changes.length), sent.changes) ? sent : null
  }

  /** A list in one version. */
  private async write(sent: { changes: Change[]; asked: Asked }) {
    const { saved } = this.core
    const again = sent === this.unanswered
    this.update({ busy: 'apply' })
    const answer = await this.server.ask('apply', sent.asked)
    const all = again && this.applying !== null
    this.applying = null
    if (!this.open) return false
    this.unanswered = null
    if ('result' in answer) {
      for (const { op } of sent.asked.operations) this.listener.onActivity('command', op, saved.revision.id)
      const list = this.core.list.filter(change => !sent.changes.includes(change))
      this.written(answer.result, { list, taken: [], refused: '', refusal: null, since: 0, typedName: null, undone: [] }, 'apply')
      // A gesture made meanwhile no longer has anything to wait for. A form filled in after the answer was lost waits for «Aplicar» as any other.
      this.goOn()
      if (all && this.core.list.length) this.applying = this.core.list
      return true
    }
    const { problem } = answer
    if (problem.refusal) this.listener.onActivity('refusal', 'apply-batch', saved.revision.id)
    else this.unanswered = sent
    this.update({ busy: '', failure: { ...problem, again: problem.refusal ? null : 'apply' } })
    return false
  }

  /** Asks what the list does. Only a refusal that came with one change over a list that the server had taken is the fault of that change. */
  private async look() {
    const { taken, saved } = this.core
    const list = this.kept()
    const grew = list.length > taken.length && sameChanges(list.slice(0, taken.length), taken)
    const next = grew && this.oneByOne ? list.slice(0, taken.length + 1) : list
    const added = grew && next.length === taken.length + 1 ? next.at(-1)! : undefined
    this.update({ busy: 'preview' })
    const asked = this.request(this.snapshot.name, stepsOf(next))
    const answer = await this.server.ask('preview', asked)
    if (!this.open) return false
    const now = this.kept()
    const stays = sameChanges(now.slice(0, next.length), next)
    if ('result' in answer) {
      const look = { result: answer.result, asked }
      this.looks.set(keyOf(next), look)
      this.wanted = !sameChanges(now, next)
      // Something of it was taken away meanwhile: shown now, it would come back to the screen. Redoing it still finds how it looks.
      if (!stays) { this.update({ busy: '' }); return true }
      const before = taken.length ? this.looks.get(keyOf(taken))?.result.document : saved.document
      if (added?.trial && before && sameVideo(answer.result.document, before)) {
        this.takeOut(added, taken)
        added.trial(null, before)
        return true
      }
      this.last = look
      const tried = next.filter(({ trial }) => trial)
      this.update({ busy: '', taken: next })
      for (const change of tried) {
        const { trial } = change
        // In place: the lists know a change by the object that it is.
        change.trial = undefined
        trial!(null, answer.result.document)
      }
      if (tried.length) this.update({})
      return true
    }
    const { problem } = answer
    if (problem.refusal) this.listener.onActivity('refusal', 'preview-batch', saved.revision.id)
    // The list changed while the server read the other one, and this answer is about nothing that is here.
    if (!stays) { this.update({ busy: '' }); return true }
    if (problem.refusal && grew && !added) { this.oneByOne = true; this.update({ busy: '' }); return true }
    if (problem.refusal && added?.trial) {
      const told = added.trial(problem, saved.document) && !problem.overtaken
      this.takeOut(added, taken)
      this.update({ misses: this.core.misses + 1 })
      if (!told) this.update({ failure: { ...problem, again: null, lost: added.name } })
      return true
    }
    this.wanted = false
    // It stayed on the screen only until this answer, and may show what is no longer on the list.
    this.last = null
    if (!problem.refusal || !added) { this.update({ busy: '', failure: { ...problem, again: 'preview' } }); return false }
    if (this.core.refused) {
      // The form that was refused before keeps its place, and what was refused now goes back, with everything that was made over it.
      const gone = now.slice(next.length - 1)
      this.update({ busy: '', list: this.core.list.filter(change => !gone.includes(change)), misses: this.core.misses + 1, failure: { ...problem, again: null, lost: added.name } })
      return false
    }
    const after = added.gesture ? [] : now.slice(next.length)
    // What came after a refused gesture was made over it. After a form that was refused, a gesture goes on without it.
    this.update({ busy: '', refused: added.id, refusal: { ...problem, again: null }, since: 0, list: [...next, ...after] })
    if (!after.length) return false
    this.goOn()
    return true
  }

  /** A control that was let go and changes nothing, or cannot be saved, leaves the list as if it had not been there. `taken`: what was before it. */
  private takeOut(change: Change, taken: Change[]) {
    const { list } = this.core
    const at = list.indexOf(change)
    this.last = this.looks.get(keyOf(taken)) ?? null
    this.update({ busy: '', list: [...list.slice(0, at), ...list.slice(at + 1).map(after => after.document ? { ...after, document: undefined } : after)] })
    this.goOn()
    this.wanted = !sameChanges(this.kept(), this.core.taken)
  }

  /** With no form left before them, the gestures have nothing to wait for, and are saved. */
  private goOn() {
    const kept = this.kept()
    const { refused } = this.core
    this.wanted = kept.length > 0
    if (!kept.length || !kept.every(change => change.gesture)) return
    this.wanted = false
    this.update({ list: this.core.list.filter(change => !kept.includes(change)), taken: [], since: refused ? kept.length : 0,
      saves: [...this.core.saves, ...kept.map(({ id, name = '', steps, document, trial }): Save => ({ id, op: 'gesture', name, steps, document, trial }))] })
  }

  private written({ revision, document }: AssemblyResult, change: Partial<Core>, how: 'gesture' | 'apply', save?: string) {
    if (!revision) throw new Error('O servidor gravou e não disse qual versão.')
    this.keep(revision.id, document)
    this.looks.clear()
    this.last = null
    // What was undone over this version when it was only on its way knows it by the name that it had here.
    const undone = (change.undone ?? this.core.undone).map(item => save && item.state === localId(save) ? { ...item, state: revision.id } : item)
    this.update({ ...change, undone, busy: '', saved: { revision, document }, history: [revision, ...this.core.history] })
    this.listener.onWritten(revision, this.leaving ? 'leaving' : how)
  }

  private request(name: string, operations: Operation[]): Asked {
    const { id } = this.core.saved.revision
    // An empty name only stops the saving: what the change does is seen all the same.
    const content = { expectedCurrentRevisionId: id, name: name.trim() || this.core.saved.revision.name, operations }
    const text = JSON.stringify(content)
    if (this.latest?.content !== text) this.latest = { content: text, requestId: crypto.randomUUID() }
    return { ...content, requestId: this.latest.requestId }
  }

  private keep(id: string, document: SequenceDocument) {
    this.documents.delete(id)
    this.documents.set(id, document)
    // Enough for a long run of undos, and a document of a long version has hundreds of KB.
    if (this.documents.size > 60) this.documents.delete(this.documents.keys().next().value!)
  }

  /** The versions one step back and one ahead, so that the first undo after the page opens is as quick as the others. */
  private readAhead() {
    const { undo, redo } = this.snapshot.targets
    for (const version of [undo, redo]) if (version && !this.documents.has(version.id) && !this.fetched.has(version.id)) {
      this.fetched.add(version.id)
      void this.server.read(version.id).then(document => {
        if (!document || !this.open) return
        this.keep(version.id, document)
        this.update({})
      })
    }
  }
}
/** What the screen reads. */
export type Writing = ReturnType<SequenceWriter['view']>

const localId = (save: string) => `local:${save}`
/** The document has the name of its version too, and a change that only gives it another one is no change. */
export const sameVideo = (one: SequenceDocument, other: SequenceDocument) => JSON.stringify({ ...one, name: '' }) === JSON.stringify({ ...other, name: '' })
/**
 * What came after a gesture that was not done, without it. The undo that would take it back goes along, or it would take back what was done before, and
 * so does the redo that would bring it. Nothing is known any more of how the others come out.
 */
function without(gone: Save, after: Save[]) {
  const done: (Save | null)[] = [gone], undone: (Save | null)[] = []
  return after.flatMap(save => {
    if (save.op !== 'undo' && save.op !== 'redo') { done.push(save); undone.length = 0; return [{ ...save, document: undefined }] }
    const [from, to] = save.op === 'undo' ? [done, undone] : [undone, done]
    const last = from.pop() ?? null
    to.push(last)
    return last === gone ? [] : [save]
  })
}
const keyOf = (list: Change[]) => list.map(change => change.id).join(' ')
/** The version that somebody made by editing, whose document this one has. */
function stateOf(history: RevisionInfo[], id: string) {
  let state = id
  for (let version = history.find(item => item.id === id); version?.restoredFromRevisionId;) {
    state = version.restoredFromRevisionId
    version = history.find(item => item.id === state)
  }
  return state
}
/** What a gesture is called in the time of edition: changing the order takes several operations, and it is one move. */
const mainOf = (steps: Operation[]) => (steps.find(step => step.op === 'move') ?? steps[0]).op
