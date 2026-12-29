/** What a version says about the others (`RevisionInfo` has it all). */
type Link = { id: string; parentRevisionId: string | null; restoredFromRevisionId: string | null }

/**
 * Where undo and redo lead from a version, or nothing. The rule is the one of ClipForge.Core/Editing/SequenceUndo.cs, which is the one that
 * counts: here it says which buttons work, and shows the answer before it arrives (docs/index.html#desfazer-refazer).
 */
export function undoTargets<T extends Link>(versions: readonly T[], current: string): { undo?: T; redo?: T } {
  const history = new Map(versions.map(version => [version.id, version]))
  const stateOf = (id: string | null) => {
    let version = history.get(id ?? '')
    while (version?.restoredFromRevisionId) version = history.get(version.restoredFromRevisionId)
    return version
  }
  const state = stateOf(current)
  const undo = history.get(state?.parentRevisionId ?? '')
  // Back through the versions as they were written, while undo or redo wrote them: the nearest one that came from this state was undone last.
  for (let version = history.get(current); version?.restoredFromRevisionId;) {
    version = history.get(version.parentRevisionId ?? '')
    const undone = version && stateOf(version.id)
    if (undone?.parentRevisionId && stateOf(undone.parentRevisionId)?.id === state?.id) return { undo, redo: undone }
  }
  return { undo }
}
