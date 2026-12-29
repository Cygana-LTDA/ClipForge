import { createContext, useContext } from 'react'

/** Reads the frame of the sequence that the video is on, or null when that moment of the recording is not in this version. */
export const PlayheadContext = createContext<(() => number | null) | null>(null)
export const usePlayhead = () => useContext(PlayheadContext)
