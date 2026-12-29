import { createContext, useContext, useState } from 'react'

/** Whether something that was let go still has no answer, and the version on the screen may not have what it does. */
export const UnansweredContext = createContext(false)

/**
 * For fields that start from the version and send everything they show. Opened before the answer to the change before them, they would show the old value,
 * and put it back with the next change (docs/index.html#palco-editado). So they wait: `held` until that answer, and then `round` is another one, for them to
 * start again. The fields that made the change are open since before it, and never wait. `about`: what they are about; with another one they open again.
 */
export function useOpening(about: string) {
  const unanswered = useContext(UnansweredContext)
  const [opened, setOpened] = useState({ about, held: unanswered, round: 0 })
  if (opened.about !== about) setOpened({ ...opened, about, held: unanswered })
  else if (opened.held && !unanswered) setOpened({ ...opened, held: false, round: opened.round + 1 })
  return opened
}
