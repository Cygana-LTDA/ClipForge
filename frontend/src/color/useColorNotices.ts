import { useEffect, useState } from 'react'
import { readNotices } from './sequenceColorApi'
import type { ColorNotice } from './sequenceColorApi'
import { emptyGrade, freshIds } from './sequenceColor'
import type { ColorCapabilities, ColorEffect, ColorLayer, Grade } from './sequenceColor'

/**
 * What the server has to say about the conversions, asked for again when the layers are others and not at every move of a control. It is only advice:
 * without an answer nothing is said. `under`: the colour of the segment that comes before the one of the sequence.
 */
export function useColorNotices(path: string, grade: Grade, under: Grade | null, known: ColorCapabilities): { notices: ColorNotice[]; growth?: string } {
  const [found, setFound] = useState<{ of: string; notices: ColorNotice[]; growth?: string }>({ of: '', notices: [] })
  // Only what the notices read, or a drag would ask at every move. The keys stay out, and the strength only says whether the layer is on.
  const shape = JSON.stringify({ grain: grade.grain, layers: [under, grade].map(part => part?.layers.map(({ id, type, options, strength, enabled, values }) =>
    ({ id, type, options, enabled, ...(strength === 0 && { strength }), ...(known.types[type]?.first && { values }) })) ?? null) })
  useEffect(() => {
    const { grain, layers: [before, own] } = JSON.parse(shape) as { grain?: ColorEffect; layers: [ColorLayer[] | null, ColorLayer[]] }
    // An untouched correction says nothing to the server, which would call it off.
    const empty = emptyGrade(known)
    const first = { ...empty, layers: before ?? [] }
    const entered = freshIds(own, first)
    const layers = [...first.layers, ...entered]
    if (layers.length > known.maxLayers) return
    const controller = new AbortController()
    const wait = setTimeout(() => {
      readNotices(path, { ...empty, layers, ...(grain && { grain }) }, controller.signal).then(({ conversions, video }) => setFound({ of: shape, growth: video?.map(({ message }) => message).join(' '), notices: conversions.flatMap(notice => {
        if (notice.layerId === null) return [notice]
        const index = entered.findIndex(layer => layer.id === notice.layerId)
        // What is about the colour of the segment is said there.
        return index < 0 ? [] : [{ ...notice, layerId: own[index].id }]
      }) }), () => {})
    }, 250)
    return () => { clearTimeout(wait); controller.abort() }
  }, [path, shape, known])
  return found.of === shape ? found : { notices: [] }
}
