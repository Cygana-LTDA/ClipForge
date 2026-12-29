import assert from 'node:assert/strict'
import test from 'node:test'
import { undoTargets } from '../src/sequence/base/sequenceUndo.ts'

type Version = { id: string; parentRevisionId: string | null; restoredFromRevisionId: string | null }

/** The same proof as SequenceUndoTests.cs: whatever is edited, undone and redone, it does what two plain stacks do. */
test('any sequence of edits, undos and redos does what two stacks do', () => {
  // The same draws in every run.
  let seed = 7
  const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647
  for (const [edits, undos] of [[.34, .33], [.1, .45], [.15, .6]]) for (let round = 0; round < 100; round++) {
    const versions: Version[] = [{ id: '0', parentRevisionId: null, restoredFromRevisionId: null }]
    const behind: string[] = [], ahead: string[] = []
    let now = '0'
    const write = (restoredFromRevisionId: string | null) => { versions.push({ id: String(versions.length), parentRevisionId: versions.at(-1)!.id, restoredFromRevisionId }) }
    for (let step = 0; step < 50; step++) {
      const draw = random()
      const { undo, redo } = undoTargets(versions, versions.at(-1)!.id)
      assert.deepEqual([Boolean(undo), Boolean(redo)], [behind.length > 0, ahead.length > 0])
      if (draw < edits) { behind.push(now); ahead.length = 0; write(null); now = versions.at(-1)!.id }
      else if (draw < edits + undos ? undo : redo) {
        const [from, to, target] = draw < edits + undos ? [behind, ahead, undo!] : [ahead, behind, redo!]
        to.push(now)
        now = from.pop()!
        // Undo gives back the version as it was, and that one may repeat another: what the person sees is the end of the chain.
        let seen = versions.find(version => version.id === target.id)!
        while (seen.restoredFromRevisionId) seen = versions.find(version => version.id === seen.restoredFromRevisionId)!
        assert.equal(seen.id, now)
        write(target.id)
      }
    }
  }
})

test('a version that is not there has nothing before or after it', () => {
  assert.deepEqual(undoTargets([], 'a'), { undo: undefined })
  assert.deepEqual(undoTargets([{ id: 'a', parentRevisionId: 'gone', restoredFromRevisionId: 'gone' }], 'a'), { undo: undefined })
})
