import { useEffect, useState } from 'react'
import { ColourCards } from './colorCards'
import type { ColorCapabilities } from './sequenceColor'

/** One place for all the cards, for as long as the area is on the page. Out of sight it holds only the pictures that are ready. */
export function useColourCards(path: string, known: ColorCapabilities, shown: boolean) {
  const [cards, setCards] = useState<ColourCards | null>(null)
  useEffect(() => {
    const made = new ColourCards(path, known)
    // It holds a place on the graphics card, which only a page that is mounted may ask for.
    // oxlint-disable-next-line react/set-state-in-effect
    setCards(made)
    return () => { made.close(); setCards(null) }
  }, [path, known])
  useEffect(() => { if (!shown) cards?.release() }, [cards, shown])
  return cards
}
