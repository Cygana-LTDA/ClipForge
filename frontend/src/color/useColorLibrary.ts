import { useCallback, useEffect, useState } from 'react'
import { listLuts, listStyles, reasonOf } from './sequenceColorApi'
import type { ColorLut, ColorStyle } from './sequenceColorApi'

export type ColorLibraryState = { luts?: ColorLut[]; styles?: ColorStyle[]; error: string; reload: () => Promise<void> }

/** The styles and the imported tables of this computer, read when the panel first needs them. */
export function useColorLibrary(wanted: boolean): ColorLibraryState {
  const [found, setFound] = useState<{ luts?: ColorLut[]; styles?: ColorStyle[]; error: string }>({ error: '' })
  const reload = useCallback(async () => {
    try {
      const [luts, styles] = await Promise.all([listLuts(), listStyles()])
      setFound({ luts, styles, error: '' })
    } catch (reason) { setFound(before => ({ ...before, error: reasonOf(reason) })) }
  }, [])
  useEffect(() => {
    // The answer comes later: nothing is drawn twice here.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (wanted) void reload()
  }, [wanted, reload])
  return { ...found, reload }
}
