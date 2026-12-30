import { useState } from 'react'
import { reasonOf } from './sequenceColorApi'

/** One request at a time, with its answer in words. */
export function useAct(reload: () => Promise<void>) {
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<{ text: string; bad: boolean }>({ text: '', bad: false })
  async function act(run: () => Promise<string>): Promise<boolean> {
    setBusy(true)
    setNote({ text: '', bad: false })
    try {
      const text = await run()
      await reload()
      setNote({ text, bad: false })
      return true
    } catch (reason) {
      setNote({ text: reasonOf(reason), bad: true })
      return false
    } finally { setBusy(false) }
  }
  const say = note.text && <p className={note.bad ? 'color-bad' : 'color-note'} role={note.bad ? 'alert' : 'status'}>{note.text}</p>
  return { busy, act, say, tell: (text: string, bad = false) => setNote({ text, bad }) }
}
