import { createContext, useContext, useState } from 'react'

/** Reads the frame of the sequence that the video is on, or null when that moment of the recording is not in this version. */
export const PlayheadContext = createContext<(() => number | null) | null>(null)
export const usePlayhead = () => useContext(PlayheadContext)

/** False while a panel that keeps its forms is out of sight. */
export const PanelShownContext = createContext(true)

/**
 * The moment that a form suggests: where the video is when the form opens, as in any editor, or `otherwise` when that is out of what the field
 * takes. It does not follow the video afterwards: the field has a button for that. A panel that comes back opens its form again, unless `keep`:
 * the person already said a time there.
 */
export function useMarker(min: number, max: number, otherwise: number, keep = false) {
  const playhead = usePlayhead()
  const shown = useContext(PanelShownContext)
  const [opened, setOpened] = useState(() => ({ shown, at: playhead?.() ?? null }))
  if (opened.shown !== shown) setOpened({ shown, at: shown && !keep ? playhead?.() ?? null : opened.at })
  const { at } = opened
  return at !== null && at >= min && at <= max ? at : otherwise
}
/** What a new title, caption or picture lasts until the person says otherwise: 3 s. */
export const suggestedLength = 90
