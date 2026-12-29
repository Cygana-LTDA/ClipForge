import { useEffect, useRef } from 'react'
import Problem from '../../sequence/base/Problem'
import { plainAdFailure } from '../../shared/plainAdReason'
import { isActiveJob, jobStatusLabels, seconds } from './adApi'
import type { JobStatus, MusicJobPlan, Track, VerticalAdDetail, VerticalAdMusicJob } from './adApi'
import { anchorName, anchorSourceLabel, baseName, NAME_LIMIT, queueNote, trackBlocker } from './adMusic'
import { NoticeLine, Technical, Trouble, Unanswered } from './AdParts'
import { CUSTOM } from './useMusic'
import type { Music } from './useMusic'

const versionName = (job: VerticalAdMusicJob) => job.outputName ?? (job.outputPath ? baseName(job.outputPath) : 'Versão com música')

function TrackOption({ track, music }: { track: Track; music: Music }) {
  const blocker = trackBlocker(track)
  return <li className="ad-track" data-blocked={!!blocker || undefined}>
    <label><input type="radio" name="ad-track" value={track.id} checked={music.track?.id === track.id} disabled={!!blocker} aria-describedby={`ad-track-${track.id}`} onChange={() => music.pickTrack(track)} />
      <span><strong>{track.title ?? track.id}</strong>{track.author && ` · ${track.author}`}</span></label>
    <small id={`ad-track-${track.id}`}>Vira em {seconds(track.dropAt)} · dura {seconds(track.duration)}{track.bpm != null && ` · ${track.bpm.toLocaleString('pt-BR')} batidas por minuto`}
      {blocker ? <><b data-bad> · {blocker}</b>{track.licenseNote && ` · nota de licença: ${track.licenseNote}`}</> : ' · licença confirmada'}
      {track.contentIdFree === false && <b data-warn> · pode ter aviso de direitos ao publicar</b>}{track.contentIdFree === true && ' · sem aviso de direitos'}</small>
  </li>
}

function Version({ job, music }: { job: VerticalAdMusicJob; music: Music }) {
  const heard = music.playing?.id === job.id
  return <li className="ad-version" data-status={job.status}>
    <strong>{versionName(job)}</strong>
    <small><b data-bad={job.status === 'failed' || undefined}>{jobStatusLabels[job.status as JobStatus] ?? job.status}</b> · {music.tracks.find(entry => entry.id === job.trackId)?.title ?? job.trackId ?? 'música'}
      {job.createdAt && ` · ${new Date(job.createdAt).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}`}</small>
    {queueNote(job, music.versions) && <p role="status">{queueNote(job, music.versions)}</p>}
    {isActiveJob(job) && <>
      <label>Andamento: {job.progress}%<progress max={100} value={job.progress} /></label>
      <button type="button" className="secondary" aria-disabled={music.busy || undefined} onClick={() => music.cancel(job)}>Cancelar</button>
    </>}
    {job.status === 'cancelled' && !job.errorMessage && <p>Nenhum arquivo ficou na pasta.</p>}
    {job.errorMessage && (job.status === 'failed' ? <Trouble said={{ text: plainAdFailure(job.errorMessage), technical: job.errorMessage }} /> : <Technical><p>{job.errorMessage}</p></Technical>)}
    {job.status === 'completed' && (job.outputExists === false ? <p role="note">O arquivo desta versão não está mais na pasta.</p>
      : <button type="button" className="secondary" aria-pressed={heard} onClick={() => music.hear(heard ? '' : job.id)}>{heard ? 'Voltar ao vídeo do anúncio' : 'Ouvir esta versão'}</button>)}
    {job.output && (job.output.lufs != null || job.output.truePeak != null) && <small>
      Volume medido: {[job.output.lufs != null && `${job.output.lufs.toLocaleString('pt-BR')} LUFS`, job.output.truePeak != null && `${job.output.truePeak.toLocaleString('pt-BR')} dBTP`].filter(Boolean).join(' · ')}</small>}
  </li>
}

export function MusicShelf({ music }: { music: Music }) {
  const { catalog, catalogProblem, tracks, jobs, jobsProblem, versions } = music
  return <>
    <button type="button" className="mini-button ad-again" aria-disabled={music.busy || undefined} onClick={music.readAgain}>Atualizar músicas</button>
    {catalogProblem && <Trouble said={catalogProblem} />}
    {catalog === undefined && !catalogProblem && <p role="status">Lendo as músicas…</p>}
    {catalog === null && <><p>Ainda não há músicas neste computador. Peça ao agente para guardar uma, com a nota de licença.</p>
      <Technical><p>As faixas ficam em <code>Clips/_trilhas/</code>, com a nota de licença, e a lista é feita por:</p><code>python verticalad/scripts/trilha/music.py scan</code></Technical></>}
    {catalog && !tracks.length && <p>A lista de músicas está vazia.</p>}
    {tracks.length > 0 && <ul className="ad-tracks" aria-label="Músicas">{tracks.map(track => <TrackOption key={track.id} track={track} music={music} />)}</ul>}
    <h3>Versões com música</h3>
    {jobsProblem && <Trouble said={jobsProblem} />}
    {!jobs && !jobsProblem && <p role="status">Procurando versões…</p>}
    {jobs && !versions.length && <p>Nenhuma ainda. Cada música aplicada vira um vídeo novo, e aparece aqui.</p>}
    {versions.length > 0 && <ul className="ad-versions">{versions.map(job => <Version key={job.id} job={job} music={music} />)}</ul>}
  </>
}

function PlanSummary({ plan, music }: { plan: MusicJobPlan; music: Music }) {
  const known = new Set(['trackId', 'dropOn', 'dropAt', 'outputName', 'outputPath', 'warnings', 'videoSource', 'dryRun', 'slug', 'track', 'appliedDropOn', 'appliedDropOnSource'])
  const extra = Object.entries(plan).filter(([key, value]) => !known.has(key) && value != null && typeof value !== 'object')
  // The answer comes to where the person is looking, as the refusals do.
  const box = useRef<HTMLElement>(null)
  useEffect(() => { box.current?.scrollIntoView({ block: 'nearest' }) }, [plan])
  return <section ref={box} className="ad-plan" aria-live="polite" aria-label="Resumo da conferência">
    <h4>{music.checked ? 'Vai ficar assim' : 'Algo mudou: confira de novo'}</h4>
    <dl className="ad-facts">
      {plan.outputPath && <div><dt>Vídeo novo</dt><dd>{baseName(plan.outputPath)}</dd></div>}
      {plan.appliedDropOn && <div><dt>A música vira</dt><dd>{anchorName(plan.appliedDropOn, music.groups)} ({anchorSourceLabel(plan.appliedDropOnSource)})</dd></div>}
      {plan.dropAt != null && <div><dt>Virada na música</dt><dd>{seconds(plan.dropAt)}</dd></div>}
    </dl>
    {!!plan.warnings?.length && <ul>{plan.warnings.map(text => <li key={text}>{text}</li>)}</ul>}
    <Technical><dl>
      {plan.outputPath && <div><dt>Arquivo</dt><dd>{plan.outputPath}</dd></div>}
      {plan.videoSource && <div><dt>Imagem usada</dt><dd>{plan.videoSource === 'stems' ? 'stems/video.mp4' : plan.videoSource === 'delivered' ? 'a do MP4 entregue' : plan.videoSource}</dd></div>}
      {extra.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'number' ? value.toLocaleString('pt-BR') : String(value)}</dd></div>)}
    </dl></Technical>
  </section>
}

export function MusicOptions({ ad, music }: { ad: VerticalAdDetail; music: Music }) {
  const { track, errors, pending, busy, anchor, anchorManual, effectiveDropAt } = music
  const possible = ad.output.exists || !!ad.stems
  return <>
    {pending && !busy && <Unanswered disabled={busy} onAgain={music.sendAgain} onDrop={music.drop}>O pedido do vídeo «{pending.request.outputName}» ainda não foi confirmado.</Unanswered>}
    <h3>{track ? track.title ?? track.id : 'Outra versão, com música'}</h3>
    <p className="ad-muted">{ad.music ? `Hoje o vídeo usa «${baseName(ad.music.file)}».` : 'Hoje o vídeo não tem música.'} A música escolhida vira um vídeo novo. O de agora fica como está, e nada é publicado.</p>
    {!possible && <p role="alert">Este anúncio ainda não tem vídeo. Peça ao agente para montar antes de pôr música.</p>}
    <form className="ad-form" noValidate onSubmit={event => { event.preventDefault(); music.check() }}>
      <fieldset>
        {errors.track && <Problem>{errors.track}</Problem>}
        <label>Quando a música vira
          <select value={anchor} aria-describedby="ad-anchor-rule" onChange={event => music.pickAnchor(event.target.value)}>
            <option value="">Padrão: {anchorName(music.fallback.anchor, music.groups)} ({anchorSourceLabel(music.fallback.source)})</option>
            {music.groups.map(group => <optgroup key={group.take} label={`Trecho ${group.take}`}>{group.options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</optgroup>)}
            <option value="end">quando entra a tela final</option>
            <option value={CUSTOM}>outro ponto, escrito à mão</option>
          </select></label>
        {anchor === CUSTOM && <label>Ponto escrito à mão
          <input value={music.customAnchor} placeholder="R4:palavra-0.1" maxLength={64} aria-invalid={!!errors.anchor} onChange={event => music.setCustomAnchor(event.target.value)} />
          <small>R1 é o começo do trecho, R1:palavra é a palavra, #2 é a segunda vez, +0.1 e -0.3 adiantam ou atrasam.</small></label>}
        {errors.anchor && <Problem>{errors.anchor}</Problem>}
        <small id="ad-anchor-rule">{effectiveDropAt != null ? `Esta música leva ${seconds(effectiveDropAt)} para virar` : 'A música leva um tempo para virar'}, então o ponto precisa estar antes disso no vídeo.
          {!anchorManual && track && (anchor ? ` A sugestão é o último começo de trecho que cabe.` : track.dropOn ? ` Esta música foi feita para virar ${anchorName(track.dropOn, music.groups)}.` : ' Nenhum começo de trecho cabe: escolha uma palavra mais cedo ou outro segundo para a virada.')}</small>
        {anchorManual && <button type="button" className="mini-button" onClick={music.suggestAnchor}>Usar o ponto sugerido</button>}
        <label>Segundo da virada na música <small>Opcional</small>
          <input value={music.dropAt} inputMode="decimal" placeholder={track?.dropAt != null ? track.dropAt.toLocaleString('pt-BR') : 'o da lista'} aria-invalid={!!errors.dropAt} onChange={event => music.writeDropAt(event.target.value)} /></label>
        {errors.dropAt && <Problem>{errors.dropAt}</Problem>}
        <label>Nome do vídeo novo
          <input value={music.name} maxLength={NAME_LIMIT} aria-invalid={!!errors.outputName} onChange={event => music.setOutputName(event.target.value)} /></label>
        {errors.outputName && <Problem>{errors.outputName}</Problem>}
        {music.named && <button type="button" className="mini-button" onClick={() => music.setOutputName(null)}>Usar o nome sugerido</button>}
        <div className="ad-actions ad-decide">
          <button type="submit" className="secondary" aria-disabled={music.locked || undefined}>Conferir</button>
          <button type="button" className="primary" aria-disabled={music.locked || !music.checked || undefined} onClick={music.apply}>Aplicar música</button>
        </div>
      </fieldset>
    </form>
    {busy && <p role="status">Esperando resposta…</p>}
    <NoticeLine notice={music.notice} />
    {music.plan && <PlanSummary plan={music.plan} music={music} />}
    <Technical>
      {ad.music && <p>Música do plano: <code>{ad.music.file}</code>{ad.music.license && ` (${ad.music.license})`}{ad.music.dropOn && <>, vira em <code>{ad.music.dropOn}</code></>}</p>}
      {track?.licenseNote && <p>Nota de licença: <code>{track.licenseNote}</code></p>}{track?.sourceUrl && <p>Origem: <code>{track.sourceUrl}</code></p>}
      {music.playing?.outputPath && <p>Versão que está tocando: <code>{music.playing.outputPath}</code></p>}
      <p>Só o som é refeito. A imagem do vídeo não é montada de novo.</p>
    </Technical>
  </>
}
