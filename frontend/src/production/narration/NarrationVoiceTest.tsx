import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import JobWaitReason from '../../shared/JobWaitReason'
import { followNarrationModels, narrationCheckingText } from './narrationModels'
import { compactSeconds, isDefinitiveMediaError, productionMediaError } from '../../shared/productionMediaApi'
import {
  cancelNarration, createNarrationTest, deleteNarrationTest, narrationJobActive, narrationTestAudio, narrationTestLimits, narrationTestTexts, readNarrationModels,
  readNarrationTests, voiceLanguageLabels, voiceOptions,
} from './productionNarrationApi'
import type { NarrationLanguage, NarrationModel, NarrationTest, NarrationTestRequest } from './productionNarrationApi'
import '../../shared/ProductionMediaPanels.css'

const statusLabels: Record<string, string> = {
  queued: 'Na fila', running: 'Gerando', cancelling: 'Cancelando', cancel_requested: 'Cancelamento solicitado', cancelled: 'Cancelado',
  completed: 'Pronto', failed: 'Falhou',
}
const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

function TestItem({ test, busy, onCancel, onDelete }: { test: NarrationTest; busy: boolean; onCancel: () => void; onDelete: () => void }) {
  const [confirming, setConfirming] = useState(false)
  const { document, job, audio } = test
  const { profile } = document
  return <li className="production-media-item">
    <div className="production-media-heading">
      <strong>Teste {test.number} · {profile.voice}</strong>
      <span className="production-status">Teste · não entra em vídeo</span>
    </div>
    <p className="production-media-metadata">{statusLabels[job.status] ?? job.status} · {voiceLanguageLabels[profile.language as NarrationLanguage] ?? profile.language}
      {profile.seed != null ? ` · seed ${profile.seed}` : ` · ${profile.speed}×`}
      {audio && ` · ${compactSeconds(audio.durationMilliseconds)}`} · <time dateTime={test.createdAt}>{dateTimeFormat.format(new Date(test.createdAt))}</time></p>
    {narrationJobActive(job) && <label className="production-media-progress">Progresso <progress value={job.progress} max={100} /> {job.progress}%</label>}
    <JobWaitReason jobId={job.id} status={job.status} />
    {job.errorMessage && <p role={job.status === 'failed' ? 'alert' : 'status'}>{job.errorMessage}</p>}
    {(job.status === 'queued' || job.status === 'running') && <button type="button" className="production-button is-danger" disabled={busy} onClick={onCancel}>Cancelar teste</button>}
    {audio && <label className="production-media-audio">Áudio completo
      <audio controls preload="none" src={narrationTestAudio(test.id)} aria-label={`Teste ${test.number}, áudio completo`} /></label>}
    <details className="production-media-collapse">
      <summary>Falas ({document.texts.length})</summary>
      <ol className="production-media-list">{document.texts.map((text, index) => <li key={index}>
        <p lang={profile.language === 'pt-br' ? 'pt-BR' : 'en'}>{text}</p>
        {audio && document.texts.length > 1 && <div className="production-media-audio">
          <audio controls preload="none" src={narrationTestAudio(test.id, index + 1)} aria-label={`Teste ${test.number}, fala ${index + 1}`} /></div>}
      </li>)}</ol>
    </details>
    {!narrationJobActive(job) && !['queued', 'running'].includes(test.transcript?.status ?? '') && (confirming
      ? <div className="production-actions" role="group" aria-label={`Apagar o teste ${test.number}`}>
        <p>Apagar o teste {test.number} e os áudios dele? Não dá para desfazer.</p>
        <button type="button" className="production-button is-danger" disabled={busy} onClick={onDelete}>Apagar de vez</button>
        <button type="button" className="production-button" autoFocus disabled={busy} onClick={() => setConfirming(false)}>Voltar</button>
      </div>
      : <button type="button" className="production-button production-media-fit" disabled={busy} onClick={() => setConfirming(true)}>Apagar teste</button>)}
  </li>
}

/** Listens to a voice through the official engine without a production; the API keeps the result out of every piece. */
export default function NarrationVoiceTest() {
  const [open, setOpen] = useState(false)
  const [models, setModels] = useState<NarrationModel[]>()
  const [tests, setTests] = useState<NarrationTest[]>()
  const [language, setLanguage] = useState<NarrationLanguage>('pt-br')
  const [choice, setChoice] = useState('')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [pollError, setPollError] = useState('')
  const [version, setVersion] = useState(0)
  // An unanswered request is repeated with the same key, so a lost reply does not spend the GPU twice.
  const unanswered = useRef<{ key: string; body: string } | null>(null)

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    followNarrationModels(readNarrationModels, controller.signal, setModels).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(productionMediaError(failure))
    })
    return () => controller.abort()
  }, [open])

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    let timer: number | undefined
    async function poll() {
      try {
        const latest = await readNarrationTests(controller.signal)
        if (controller.signal.aborted) return
        setTests(latest)
        setPollError('')
        if (latest.some(test => narrationJobActive(test.job))) timer = window.setTimeout(() => void poll(), 1500)
      } catch (failure) {
        if (controller.signal.aborted) return
        setPollError(productionMediaError(failure))
        timer = window.setTimeout(() => void poll(), 3500)
      }
    }
    void poll()
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [open, version])

  const options = voiceOptions(models ?? [], language)
  const selected = options.find(option => option.key === choice)
  const gpu = !!selected?.model.supportsSeed
  const spoken = narrationTestTexts(text)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || selected.reason || spoken.problem) return
    const values = new FormData(event.currentTarget)
    const seed = String(values.get('seed') ?? '').trim()
    const style = String(values.get('style') ?? '').trim()
    const request: NarrationTestRequest = {
      modelId: selected.model.id, voice: selected.voice, language, texts: spoken.texts, speed: gpu ? 1 : Number(values.get('speed')),
      seed: gpu && seed ? Number(seed) : undefined, style: gpu && selected.model.supportsStyle && style ? style : undefined,
    }
    const body = JSON.stringify(request)
    if (unanswered.current?.body !== body) unanswered.current = { key: crypto.randomUUID(), body }
    setBusy(true)
    setError('')
    try {
      await createNarrationTest(request, unanswered.current.key)
      unanswered.current = null
      setVersion(value => value + 1)
    } catch (failure) {
      if (isDefinitiveMediaError(failure)) unanswered.current = null
      setError(productionMediaError(failure))
    } finally {
      setBusy(false)
    }
  }

  async function change(action: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    try {
      await action()
      setVersion(value => value + 1)
    } catch (failure) {
      setError(productionMediaError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="production-panel production-media-panel" aria-label="Teste de voz">
    <details onToggle={event => { if (event.target === event.currentTarget) setOpen(event.currentTarget.open) }}>
      <summary>Ouvir uma voz (teste)</summary>
      <p className="production-media-metadata">Gera algumas falas com a voz escolhida, sem abrir uma produção. O resultado serve só para ouvir: não entra em vídeo, render nem publicação.</p>
      {!models && !error && <p role="status">Consultando vozes…</p>}
      {error && <p className="production-feedback is-error" role="alert">{error}</p>}
      {models?.some(model => model.checking) && <p role="status">{narrationCheckingText}</p>}
      {models && <form className="production-form" onSubmit={event => void submit(event)}>
        <fieldset className="production-media-fields" disabled={busy}>
          <label>Idioma<select value={language} onChange={event => { setLanguage(event.target.value as NarrationLanguage); setChoice('') }}>
            {Object.entries(voiceLanguageLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Voz<select required value={choice} onChange={event => setChoice(event.target.value)}>
            <option value="">Escolha uma voz</option>
            {options.map(option => <option key={option.key} value={option.key} disabled={!!option.reason}>
              {option.voice} · {option.model.id}{option.reason ? ' · indisponível' : ''}</option>)}
          </select></label>
          {gpu
            ? <label key="seed">Seed (opcional)<input name="seed" type="number" min={0} max={2147483647} step={1} placeholder="1" /></label>
            : <label key="speed">Velocidade<input name="speed" type="number" required min={0.7} max={1.3} step={0.01} defaultValue={1} /></label>}
          {selected?.model.supportsStyle && <label>Instrução de estilo (opcional)<input name="style" maxLength={300} placeholder="Ex.: tom curioso, ritmo de conversa" /></label>}
        </fieldset>
        {options.some(option => option.reason) && <ul className="production-media-blocks" aria-label="Vozes indisponíveis">
          {options.filter(option => option.reason).map(option => <li key={option.key}>{option.voice} ({option.model.id}): {option.reason}</li>)}
        </ul>}
        <label>Falas, uma por linha (até {narrationTestLimits.texts})
          <textarea rows={4} required value={text} disabled={busy} onChange={event => setText(event.target.value)} /></label>
        {spoken.problem && text.trim() && <p role="status">{spoken.problem}</p>}
        <button type="submit" className="production-button is-primary production-media-fit" disabled={busy || !selected || !!selected.reason || !!spoken.problem}>Gerar teste</button>
      </form>}
      {pollError && <p role="status">Falha ao consultar os testes. Nova consulta em instantes. {pollError}</p>}
      {!!tests?.length && <ul className="production-media-list" aria-label="Testes de voz">
        {tests.map(test => <TestItem key={test.id} test={test} busy={busy} onCancel={() => void change(() => cancelNarration(test.job.id))}
          onDelete={() => void change(() => deleteNarrationTest(test.id))} />)}
      </ul>}
    </details>
  </section>
}
