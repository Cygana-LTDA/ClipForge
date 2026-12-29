import { Fragment, useEffect, useRef, useState } from 'react'
import { API, request } from '../../shared/projectMedia'
import type { Operation } from '../../sequence/base/sequenceAssembly'
import type { ReviewJob } from '../../sequence/base/sequenceReviewApi'
import type { AudioProfile as Profile } from '../../sequence/base/sequenceFormat'
import { useSequenceScreen } from '../../sequence/base/useSequenceScreen'

export type LevelAdjustment = 'measure' | 'gain' | 'normalize'
export type StagePause = (operations: Operation[]) => boolean
type Limit = { reason: 'true-peak' | 'gain-range'; desiredGainDb: number; shortfallLu: number }
type Reading = { integratedLufs: number | null; truePeakDbtp: number | null }
type Check = { withinLoudness: boolean | null; withinPeak: boolean | null }
type LevelReport = {
  exportJobId: string; exportSha256: string; profile: Profile; before: Reading; beforeCheck: Check
  appliedGainDb: number | null; estimatedAfter: Reading | null; measuredAfter: Reading | null; afterCheck: Check | null
  startSample: number; endSample: number; sampleRate: number; limit?: Limit; limiterApplied?: boolean
}
type Word = { index: number; startSeconds: number; endSeconds: number; text: string }
type PauseReport = {
  leftWord: Word; rightWord: Word; transcriptRevisionId: string; transcriptSha256: string
  marginFrames: number; cutStartFrame: number; cutEndFrame: number; operations: Operation[]
}
const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
const format = (value: number | null, unit: string) => value === null ? 'Sem leitura' : `${number.format(value)} ${unit}`
const describe = (profile: Profile) => `${format(profile.targetLufs, 'LUFS')} ± ${format(profile.toleranceLufs, 'LU')}, teto ${format(profile.maxTruePeakDbtp, 'dBTP')}`
const assessment = (value: boolean | null) => value === null ? 'Sem leitura' : value ? 'Dentro do perfil' : 'Fora do perfil'

export function AudioLevelFields({ path, jobs, exportJobId, setExportJobId, adjustment, setAdjustment }: {
  path: string; jobs: ReviewJob[]; exportJobId: string; setExportJobId: (id: string) => void
  adjustment: LevelAdjustment; setAdjustment: (adjustment: LevelAdjustment) => void
}) {
  const { report: profile, failure } = useReport<{ audioLevel: { profile: Profile; profiles: { id: string; profile: Profile }[] } }>(path)
  const { limits } = useSequenceScreen()
  // Each screen has its own local profile; the general one is that of the vertical.
  const local = limits?.audioLevel ?? profile?.audioLevel.profile
  const [choice, setChoice] = useState('local')
  const start = profile?.audioLevel.profiles.find(entry => entry.id === choice)?.profile ?? local
  return <>
    <label>MP4 confirmado
      <select name="exportJobId" required value={exportJobId} onChange={event => setExportJobId(event.target.value)}>
        <option value="" disabled>Escolha uma exportação desta versão</option>
        {jobs.map(job => <option key={job.id} value={job.id}>MP4 · {job.id.slice(0, 8)}</option>)}
      </select>
    </label>
    {jobs.length === 0 && <p>Gere uma exportação MP4 desta versão para medir seus níveis.</p>}
    <label>Ajuste de nível
      <select value={adjustment} onChange={event => setAdjustment(event.target.value as LevelAdjustment)}>
        <option value="measure">Medir MP4</option>
        <option value="gain">Ganho manual e escuta A/B</option>
        <option value="normalize">Normalizar e comparar A/B</option>
      </select>
    </label>
    {adjustment === 'gain' && <label>Ganho em dB<input name="gainDb" type="number" min="-24" max="24" step="0.01" defaultValue="0" required /></label>}
    {adjustment === 'normalize' && <label className="sequence-audio-check"><input type="checkbox" name="limiter" />
      Segurar os picos com limitador se o teto impedir de chegar ao alvo
    </label>}
    {failure && <p role="alert">{failure}</p>}
    {profile && local && start && <fieldset className="sequence-audio-profile">
      <legend>Perfil de entrega</legend>
      <label>Perfil<select value={choice} onChange={event => setChoice(event.target.value)}>
        <option value="local">Padrão local · {describe(local)}</option>
        {profile.audioLevel.profiles.map(entry => <option key={entry.id} value={entry.id}>
          {entry.id === 'clips' ? 'Clipes' : entry.id} · {describe(entry.profile)}</option>)}
        <option value="custom">Outros valores</option>
      </select></label>
      {choice !== 'local' && <Fragment key={choice}>
        <input type="hidden" name="customAudioProfile" value="1" />
        <label>Alvo em LUFS<input required name="targetLufs" type="number" min="-36" max="-8" step="0.01"
          defaultValue={start.targetLufs} /></label>
        <label>Tolerância em LU<input required name="toleranceLufs" type="number" min="0.1" max="6" step="0.01"
          defaultValue={start.toleranceLufs} /></label>
        <label>Teto em dBTP<input required name="maxTruePeakDbtp" type="number" min="-9" max="-0.1" step="0.01"
          defaultValue={start.maxTruePeakDbtp} /></label>
      </Fragment>}
    </fieldset>}
  </>
}

function useReport<T>(path: string) {
  const [report, setReport] = useState<T | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<T>(path, { signal: controller.signal }).then(setReport)
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path])
  return { report, failure }
}

export function AudioLevelReport({ path, link }: { path: string; link: string }) {
  const { report, failure } = useReport<LevelReport>(path + '/artifact')
  if (failure) return <p role="alert">{failure}</p>
  if (!report) return <p role="status">Carregando medições do MP4…</p>
  const { profile, before, beforeCheck, measuredAfter, afterCheck, estimatedAfter } = report
  return <div className="sequence-review-recovery">
    <p>Perfil desta execução · {format(profile.targetLufs, 'LUFS')} ± {format(profile.toleranceLufs, 'LU')}
      {' · teto '}{format(profile.maxTruePeakDbtp, 'dBTP')}</p>
    <LevelValues label="MP4 de exportação" reading={before} check={beforeCheck} />
    {estimatedAfter && <p>Ganho de {format(report.appliedGainDb, 'dB')} · estimativa linear de{' '}
      {format(estimatedAfter.integratedLufs, 'LUFS')} e {format(estimatedAfter.truePeakDbtp, 'dBTP')}.</p>}
    {report.limiterApplied && <p>Ganho de {format(report.appliedGainDb, 'dB')} com limitador segurando os picos abaixo do teto.</p>}
    {report.limit && <p role="alert">{limitMessage(report.limit, profile, afterCheck)}</p>}
    {measuredAfter && afterCheck && <>
      <LevelValues label="MP4 ajustado, medido após AAC" reading={measuredAfter} check={afterCheck} />
      <p>Escuta de {format(report.startSample / report.sampleRate, 's')} a {format(report.endSample / report.sampleRate, 's')}.</p>
      <AudioPair path={path + '/audio-level'} before="Antes do ajuste" after="Com ajuste de nível" />
      <a href={API + path + '/audio-level/mp4?download=true'} download>Baixar MP4 com ajuste de nível</a>
    </>}
    <div><a href={link}>Link da revisão de nível</a></div>
    <details className="sequence-review-receipt"><summary>MP4 medido</summary>
      <p>Exportação <code>{report.exportJobId}</code></p><p>SHA-256 <code>{report.exportSha256}</code></p>
    </details>
  </div>
}

/** The reading alone says "out of profile"; this says why the gain stopped and what can be done about it. */
function limitMessage(limit: Limit, profile: Profile, check: Check | null) {
  const reach = check?.withinLoudness ? 'ainda dentro da tolerância' : 'fora da tolerância'
  const gap = `O volume parou ${format(limit.shortfallLu, 'LU')} antes do alvo de ${format(profile.targetLufs, 'LUFS')}, ${reach}`
  return limit.reason === 'true-peak'
    ? `${gap}: um ganho de ${format(limit.desiredGainDb, 'dB')} faria os picos passarem do teto de ${format(profile.maxTruePeakDbtp, 'dBTP')}. Para chegar ao alvo, repita com o limitador ou baixe os picos na mixagem.`
    : `${gap}: o ajuste vai no máximo a 24 dB, e o alvo pede ${format(limit.desiredGainDb, 'dB')}.`
}

function LevelValues({ label, reading, check }: { label: string; reading: Reading; check: Check }) {
  return <div><strong>{label}</strong>
    <ul>
      <li>Loudness integrado · {format(reading.integratedLufs, 'LUFS')} · {assessment(check.withinLoudness)}</li>
      <li>Pico verdadeiro · {format(reading.truePeakDbtp, 'dBTP')} · {assessment(check.withinPeak)}</li>
    </ul>
  </div>
}

export function PauseCutReport({ path, alertLink, stage }: { path: string; alertLink: string; stage?: StagePause }) {
  const { report, failure } = useReport<PauseReport>(path + '/artifact')
  const [reviewed, setReviewed] = useState(false)
  const [status, setStatus] = useState<'staged' | 'conflict' | ''>('')
  if (failure) return <p role="alert">{failure}</p>
  if (!report) return <p role="status">Carregando bordas e escuta da pausa…</p>
  const removedFrames = report.cutEndFrame - report.cutStartFrame
  return <div className="sequence-review-recovery">
    <p>Bordas de fala na transcrição vinculada</p>
    <ul>
      <li>Antes · palavra {report.leftWord.index} · {report.leftWord.text} · fim em {format(report.leftWord.endSeconds, 's')}</li>
      <li>Depois · palavra {report.rightWord.index} · {report.rightWord.text} · início em {format(report.rightWord.startSeconds, 's')}</li>
    </ul>
    <p>Remover quadros {report.cutStartFrame}–{report.cutEndFrame} (fim exclusivo), {format(removedFrames / 30, 's')}.
      Margem de pelo menos {report.marginFrames} quadros por borda.</p>
    <AudioPair path={path + '/pause-cut'} before="Pausa original" after="Pausa encurtada" />
    {stage && <>
      <label className="sequence-audio-check"><input type="checkbox" checked={reviewed}
        onChange={event => { setReviewed(event.target.checked); setStatus('') }} />
        Ouvi a emenda e conferi a fala e a intenção da pausa
      </label>
      <button type="button" className="secondary" disabled={!reviewed}
        onClick={() => setStatus(stage(report.operations) ? 'staged' : 'conflict')}>Adicionar corte de pausa ao lote</button>
      {status === 'staged' && <p role="status">Corte adicionado. Simule o lote antes de aplicar.</p>}
      {status === 'conflict' && <p role="alert">Resolva o lote em andamento antes de carregar esta montagem.</p>}
    </>}
    <div><a href={alertLink}>Voltar ao alerta para editar a margem</a></div>
    <details className="sequence-review-receipt"><summary>Identidade da transcrição</summary>
      <p>Revisão <code>{report.transcriptRevisionId}</code></p><p>SHA-256 <code>{report.transcriptSha256}</code></p>
    </details>
  </div>
}

function AudioPair({ path, before, after }: { path: string; before: string; after: string }) {
  const first = useRef<HTMLAudioElement>(null)
  const second = useRef<HTMLAudioElement>(null)
  const [failure, setFailure] = useState('')
  return <>
    <div className="sequence-review-recovery-players">
      <div><strong>{before}</strong><audio ref={first} aria-label={before} controls preload="metadata" src={API + path + '/before'}
        onPlay={() => second.current?.pause()} onError={() => setFailure(`Falha no WAV ${before.toLowerCase()}.`)} /></div>
      <div><strong>{after}</strong><audio ref={second} aria-label={after} controls preload="metadata" src={API + path + '/after'}
        onPlay={() => first.current?.pause()} onError={() => setFailure(`Falha no WAV ${after.toLowerCase()}.`)} /></div>
    </div>
    {failure && <p role="alert">{failure}</p>}
  </>
}
