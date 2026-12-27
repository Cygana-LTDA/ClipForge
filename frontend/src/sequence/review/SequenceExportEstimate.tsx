import { useEffect, useState } from 'react'
import { request } from '../../shared/projectMedia'

/** What an export of a saved version should take. The bytes are only what the grain adds. */
const readExportEstimate = (path: string, revisionId: string, signal: AbortSignal) =>
  request<{ frames: number; seconds: number; grainBytes: number; grainMostBytes: number }>(`${path}/revisions/${revisionId}/export-estimate`, { signal })

const megabytes = (bytes: number) => `${Math.max(1, Math.round(bytes / 1e6))} MB`
const time = (seconds: number) => (seconds < 90 ? `${Math.max(1, Math.round(seconds))} segundos` : `${Math.round(seconds / 60)} minutos`)

/** What an export of this version should take, before it is asked for. It is only advice: without an answer nothing is said. */
export default function SequenceExportEstimate({ path, revisionId }: { path: string; revisionId: string }) {
  const [found, setFound] = useState<{ of: string } & Awaited<ReturnType<typeof readExportEstimate>> | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    readExportEstimate(path, revisionId, controller.signal).then(value => setFound({ ...value, of: revisionId }), () => {})
    return () => controller.abort()
  }, [path, revisionId])
  if (found?.of !== revisionId) return null
  return <p role="status" className="sequence-estimate">Deve levar perto de {time(found.seconds)}, fora a espera na fila.
    {found.grainBytes > 0 && ` O grão de filme soma cerca de ${megabytes(found.grainBytes)} ao arquivo, e até ${megabytes(found.grainMostBytes)} em cenas lisas.`}</p>
}
