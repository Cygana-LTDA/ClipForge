import type { ListeningDecisionKind, ListeningItem, PendingDecision } from './adApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

export const PREROLL_SECONDS = 0.3
export const CAPTION_LIMIT = 120

export type Status = 'pending' | 'decided' | 'resolved'
export const statusLabels: Record<Status, string> = { pending: 'A decidir', decided: 'Decidido', resolved: 'Resolvido' }

/** Items the API marks as pending; older answers without `pending` fall back to the contract rule. */
export const isPendingItem = (item: ListeningItem) => item.pending ?? (!item.resolved && (!item.decision || !!item.decision.stale))

export function itemStatus(item: ListeningItem): Status {
  if (isPendingItem(item)) return 'pending'
  return item.resolved ? 'resolved' : 'decided'
}

export function sameAction(pending: PendingDecision, itemId: string, decision: ListeningDecisionKind, caption?: string) {
  return pending.itemId === itemId && pending.decision === decision && (pending.caption ?? '') === (caption ?? '')
}

/** What a point is called where its place in the list is not in sight. */
export const pointName = (item: ListeningItem | undefined, kinds: Record<string, string>) =>
  !item ? 'um ponto' : item.expected ? `«${item.expected}»` : `«${kinds[item.kind] ?? item.kind}${item.take ? `, trecho ${item.take}` : ''}»`

/** The next one to decide, going back to the start of the list after the last. */
export function nextPendingAfter(items: ListeningItem[], itemId: string) {
  const start = items.findIndex(item => item.id === itemId)
  for (let offset = 1; offset <= items.length; offset++) {
    const candidate = items[(start + offset) % items.length]
    if (candidate.id !== itemId && isPendingItem(candidate)) return candidate
  }
}

const plain = (word: string) => word.toLocaleLowerCase('pt-BR').replace(/[^\p{L}\p{N}]/gu, '')
const wordsOf = (text: string) => text.split(/\s+/).filter(Boolean)

/** The words that were heard, each with whether it is missing from the caption: the longest run of words that both have in common stays unmarked. */
export function heardWords(expected: string, heard: string) {
  const a = wordsOf(expected).map(plain)
  const words = wordsOf(heard)
  const b = words.map(plain)
  const table = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) {
    table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1])
  }
  const marks: boolean[] = []
  let i = 0
  while (marks.length < b.length) {
    const j = marks.length
    if (i < a.length && a[i] === b[j]) { marks.push(false); i++ }
    else if (i < a.length && table[i + 1][j] >= table[i][j + 1]) i++
    else marks.push(true)
  }
  return words.map((word, index) => ({ word, differs: marks[index] }))
}
