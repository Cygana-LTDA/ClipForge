import { useEffect, useRef, useState } from 'react'
import { API, request } from '../../shared/projectMedia'

type Side = 'before' | 'after'
/** What the listening uses of clipforge.sequence-voice-comparison v1 (docs/index.html#api-comparacao-voz-sequencia). */
type Report = { startSample: number; endSample: number; sampleRate: number; beforeLufs: number | null; afterLufs: number | null
  beforeGainDb: number; afterGainDb: number }
const names: Record<Side, string> = { before: 'Antes', after: 'Depois' }
const number = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })

/** Both sides play together and only one is heard, so changing sides keeps the exact point of the speech. */
export default function SequenceVoiceComparison({ path, link }: { path: string; link: string }) {
  const players = useRef<Record<Side, HTMLAudioElement | null>>({ before: null, after: null })
  const [report, setReport] = useState<Report | null>(null)
  const [side, setSide] = useState<Side>('before')
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [failure, setFailure] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<Report>(path + '/artifact', { signal: controller.signal }).then(setReport)
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path])

  const both = (action: (player: HTMLAudioElement) => void) =>
    Object.values(players.current).forEach(player => { if (player) action(player) })
  function seek(seconds: number) {
    both(player => { player.currentTime = seconds })
    setTime(seconds)
  }
  async function toggle() {
    if (playing) { both(player => player.pause()); return }
    const heard = players.current[side]
    if (!heard) return
    seek(heard.ended ? 0 : heard.currentTime)
    try { await Promise.all(Object.values(players.current).map(player => player?.play())) }
    catch (error) { both(player => player.pause()); setFailure((error as Error).message) }
  }
  function choose(next: Side) {
    const from = players.current[side]
    const to = players.current[next]
    if (!from || !to || next === side) return
    // Two players may drift by a few milliseconds; a seek is audible, so it is done only when the difference would be too.
    if (Math.abs(to.currentTime - from.currentTime) > .03) to.currentTime = from.currentTime
    to.muted = false
    from.muted = true
    setSide(next)
  }

  if (failure) return <p role="alert">{failure}</p>
  if (!report) return <p role="status">Carregando a comparação…</p>
  const { sampleRate, beforeLufs, afterLufs } = report
  const duration = (report.endSample - report.startSample) / sampleRate
  const measured = beforeLufs !== null && afterLufs !== null
  const lowered = Math.abs(report.beforeGainDb + report.afterGainDb)
  return <div className="sequence-review-recovery">
    {(['before', 'after'] as const).map(which => <audio key={which} ref={player => { players.current[which] = player }}
      src={`${API}${path}/voice-comparison/${which}`} preload="auto" muted={which !== side}
      onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
      onTimeUpdate={event => { if (which === side) setTime(event.currentTarget.currentTime) }}
      onError={() => setFailure(`Falha ao carregar o som de «${names[which]}».`)} />)}
    <div className="voice-listen">
      <button type="button" className="primary" onClick={() => void toggle()}>{playing ? 'Pausar' : 'Ouvir'}</button>
      <div className="assembly-actions" role="group" aria-label="Lado que se ouve">
        {(['before', 'after'] as const).map(which => <button key={which} type="button" className="secondary" aria-pressed={which === side}
          onClick={() => choose(which)}>{names[which]}</button>)}
      </div>
      <input type="range" min={0} max={duration} step={.01} value={Math.min(time, duration)} aria-label="Ponto da escuta"
        onChange={event => seek(Number(event.target.value))} />
      <output>{number.format(time)} de {number.format(duration)} s</output>
    </div>
    <p>{measured ? 'Os dois lados tocam no mesmo volume.' + (lowered < .05 ? ''
      : ` Só nesta escuta, «${names[report.beforeGainDb < 0 ? 'before' : 'after']}» baixou ${number.format(lowered)} dB.`)
      : 'Há pouco som neste pedaço para medir: os volumes não foram igualados.'}</p>
    <div className="sequence-heading">
      <a href={link}>Link deste resultado</a>
      {(['before', 'after'] as const).map(which => <a key={which} href={`${API}${path}/voice-comparison/${which}?download=true`} download>
        Baixar o som · {names[which].toLowerCase()}</a>)}
    </div>
  </div>
}
