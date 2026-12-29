import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API, request } from '../../shared/projectMedia'
import type { BrollAsset, SequenceRevision } from '../base/sequenceAssembly'
import { AssetCredits } from '../base/SequenceAssetImport'
import { TimeField } from '../base/SequenceTimeFields'
import { clockText, lengthText } from '../base/sequenceTime'
import { jsonPost } from '../base/sequenceReviewApi'
import type { Hold, ReviewJob } from '../base/sequenceReviewApi'

const tagLabels = { title: 'Título', description: 'Descrição', language: 'Idioma', author: 'Autoria', credits: 'Créditos' }
type Tag = keyof typeof tagLabels
type Source = { jobId: string; kind: 'export' | 'adjusted-audio' }
type Editorial = {
  account: string; audience: string; opening: string; callToAction?: string; title: string; description?: string
  postText?: string; language: string; author?: string; credits: string[]; coverFrame?: number | null
}
type VariantRequest = {
  schema: 'clipforge.sequence-account-variant'; version: 1; requestId: string; source: Source; editorial: Editorial; embed: string[]
}
type VariantPlan = {
  revisionId: string; revisionSha256: string; movie: Source & { artifact: { sha256: string } }; editorial: Editorial
  mp4Tags: Partial<Record<Tag, string>>; durationFrames: number
  brollCredits?: BrollAsset[]
}
type Preview = { plan: VariantPlan; previewSha256: string }
type Variant = {
  manifest: {
    id: string; plan: VariantPlan; approval: { approvedAt: string }; videoMode: 'byte-copy' | 'stream-copy'
    files: { path: string; sha256: string }[]
  }
  manifestSha256: string; replayed: boolean
}
type VariantPage = { items: Variant[]; nextOffset: number | null }
const field = (fields: FormData, name: string) => String(fields.get(name) ?? '')
const optional = (fields: FormData, name: string) => field(fields, name) || undefined

function movieUrl(reviewsPath: string, source: Source) {
  return API + reviewsPath + '/' + source.jobId + (source.kind === 'export' ? '/artifact' : '/audio-level/mp4')
}

function sourceLabel(source: Source) {
  return (source.kind === 'export' ? 'Vídeo exportado' : 'Vídeo com o volume acertado') + ' · ' + source.jobId.slice(0, 4)
}

export default function SequenceAccountVariants({ path, reviewsPath, revision, hold, jobs }: {
  path: string; reviewsPath: string; revision: SequenceRevision; hold: Hold; jobs: ReviewJob[]
}) {
  const id = useId()
  const resultRef = useRef<HTMLElement>(null)
  const operation = useRef<AbortController | null>(null)
  const shown = useRef(path)
  useEffect(() => { shown.current = path }, [path])
  const [sourceId, setSourceId] = useState('')
  const [draft, setDraft] = useState<{ input: VariantRequest; preview: Preview } | null>(null)
  const [approved, setApproved] = useState(false)
  const [variants, setVariants] = useState<Variant[] | null>(null)
  const [nextOffset, setNextOffset] = useState<number | null>(null)
  const [pending, setPending] = useState<'preview' | 'export' | null>(null)
  const [paging, setPaging] = useState(false)
  const [failure, setFailure] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [message, setMessage] = useState('')
  // What was seen and approved is of one version, and goes with it. What was written for the account stays.
  const [version, setVersion] = useState(path)
  if (version !== path) {
    setVersion(path)
    invalidate()
    setVariants(null)
    setNextOffset(null)
    setHistoryError('')
  }
  const sources: Source[] = []
  for (const job of jobs) {
    if (job.status !== 'completed' || !job.result) continue
    if (job.spec.mode === 'export') sources.push({ jobId: job.id, kind: 'export' })
    if (job.spec.audioLevel && job.spec.audioLevel.adjustment !== 'measure')
      sources.push({ jobId: job.id, kind: 'adjusted-audio' })
  }
  const source = sources.find(item => item.jobId === sourceId)

  useEffect(() => {
    const controller = new AbortController()
    void request<VariantPage>(path, { signal: controller.signal }).then(({ items, nextOffset }) => {
      setVariants(items)
      setNextOffset(nextOffset)
    }).catch((error: Error) => { if (!controller.signal.aborted) setHistoryError(error.message) })
    return () => { controller.abort(); operation.current?.abort() }
  }, [path])

  function invalidate() {
    setDraft(null)
    setApproved(false)
    setFailure('')
    setMessage('')
  }

  async function preview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!source || hold || operation.current) return
    const fields = new FormData(event.currentTarget)
    const coverFrame = optional(fields, 'coverFrame')
    const input: VariantRequest = {
      schema: 'clipforge.sequence-account-variant', version: 1, requestId: crypto.randomUUID(), source,
      editorial: {
        account: field(fields, 'account'), audience: field(fields, 'audience'), opening: field(fields, 'opening'),
        callToAction: optional(fields, 'callToAction'), title: field(fields, 'title'), description: optional(fields, 'description'),
        postText: optional(fields, 'postText'), language: field(fields, 'language'), author: optional(fields, 'author'),
        credits: field(fields, 'credits').split(/\r?\n/).filter(Boolean), coverFrame: coverFrame === undefined ? undefined : Number(coverFrame),
      },
      embed: fields.getAll('tag').map(String),
    }
    invalidate()
    await run('preview', async signal => {
      const result = await request<Preview>(path + '/preview', { ...jsonPost(input), signal })
      setDraft({ input, preview: result })
      window.requestAnimationFrame(() => {
        resultRef.current?.focus({ preventScroll: true })
        resultRef.current?.scrollIntoView({ block: 'start' })
      })
    })
  }

  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft || !approved || hold || operation.current) return
    await run('export', async signal => {
      const output = await request<Variant>(path, { ...jsonPost({
        ...draft.input, approved: true, previewSha256: draft.preview.previewSha256,
      }), signal })
      const alreadyListed = variants?.some(item => item.manifest.id === output.manifest.id) ?? false
      setVariants(items => [output, ...(items ?? []).filter(item => item.manifest.id !== output.manifest.id)])
      if (!alreadyListed) setNextOffset(offset => offset === null ? null : offset + 1)
      setDraft(null)
      setApproved(false)
      setMessage('Pronto. Está na lista abaixo, para baixar.')
    })
  }

  async function run(action: 'preview' | 'export', submit: (signal: AbortSignal) => Promise<void>) {
    const controller = new AbortController()
    operation.current = controller
    setFailure('')
    setMessage('')
    setPending(action)
    try { await submit(controller.signal) }
    catch (error) {
      if (controller.signal.aborted) setMessage(action === 'preview' ? 'Cancelado.' :
        'Cancelado. Você pode gerar de novo sem preencher outra vez.')
      else setFailure((error as Error).message)
    } finally { operation.current = null; setPending(null) }
  }

  async function loadHistory(offset: number) {
    setPaging(true)
    setHistoryError('')
    try {
      const page = await request<VariantPage>(path + '?offset=' + offset)
      if (shown.current !== path) return
      setVariants(items => offset === 0 ? page.items : [...(items ?? []),
        ...page.items.filter(item => !items?.some(previous => previous.manifest.id === item.manifest.id))])
      setNextOffset(page.nextOffset)
    } catch (error) { if (shown.current === path) setHistoryError((error as Error).message) }
    finally { setPaging(false) }
  }

  return <section className="sequence-variants" aria-label="Uma versão por conta">
    <h3>Uma versão por conta</h3>
    {!sources.length && <p>Exporte esta versão primeiro. Depois, prepare aqui o vídeo e o texto de cada conta.</p>}
    {hold && sources.length > 0 && <p role="status" className="sequence-refused">{hold.why}</p>}
    <form className="sequence-form" hidden={!sources.length} onSubmit={event => void preview(event)} onChange={invalidate}>
      <fieldset className="sequence-variant-fields" disabled={pending !== null}>
        <label>Qual vídeo
          <select required value={sourceId} onChange={event => setSourceId(event.target.value)}>
            <option value="">Escolha um vídeo</option>
            {sources.map(item => <option key={item.jobId} value={item.jobId}>{sourceLabel(item)}</option>)}
          </select>
        </label>
        {source && <video key={source.jobId} controls preload="none" src={movieUrl(reviewsPath, source)} aria-label="O vídeo escolhido" />}
        <div className="assembly-pair">
          <TextField label="Conta de destino" name="account" max={120} required placeholder="instagram:@conta" />
          <TextField label="Idioma" name="language" max={53} required placeholder="pt-BR" />
        </div>
        <div className="assembly-pair">
          <TextField label="Público" name="audience" max={500} required multiline />
          <TextField label="Abertura" name="opening" max={500} required multiline />
        </div>
        <TextField label="Chamada" name="callToAction" max={500} multiline />
        <TextField label="Título" name="title" max={160} required />
        <p>Preencha a descrição ou o texto da postagem.</p>
        <TextField label="Descrição" name="description" max={5000} multiline />
        <TextField label="Texto da postagem" name="postText" max={5000} multiline />
        <TextField label="Autoria" name="author" max={160} />
        <label>Créditos, um por linha<textarea name="credits" rows={2} maxLength={3611} /></label>
        <TimeField label="Imagem da capa em" name="coverFrame" required={false} max={revision.document.durationFrames - 1} from={0} onFrames={invalidate} />
        <fieldset className="sequence-variant-tags">
          <legend>Gravar dentro do arquivo de vídeo</legend>
          {Object.entries(tagLabels).map(([key, label]) => <label className="sequence-variant-check" key={key}>
            <input type="checkbox" name="tag" value={key} />{label}
          </label>)}
        </fieldset>
        <button type="submit" disabled={!source || hold !== null}>Ver antes de gerar</button>
      </fieldset>
    </form>
    {draft && <section ref={resultRef} tabIndex={-1} aria-labelledby={id} className="sequence-variant-preview">
      <h4 id={id}>Como vai ficar</h4>
      <VariantFields plan={draft.preview.plan} version={revision.revision.number} />
      <form onSubmit={event => void confirm(event)}>
        <label className="sequence-variant-check">
          <input type="checkbox" checked={approved} onChange={event => setApproved(event.target.checked)} disabled={pending !== null} />
          Aprovo esta versão e este vídeo para a conta escolhida.
        </label>
        <button type="submit" disabled={!approved || hold !== null || pending !== null}>Gerar neste computador</button>
      </form>
    </section>}
    {pending && <div className="sequence-feedback">
      <p role="status">{pending === 'preview' ? 'Conferindo o vídeo…' : 'Preparando e conferindo os arquivos…'}</p>
      <button className="secondary" type="button" onClick={() => operation.current?.abort()}>Cancelar</button>
    </div>}
    {failure && <p role="alert">{failure}</p>}
    {message && <p role="status">{message}</p>}
    <div className="sequence-variant-history">
      <h4>Já geradas nesta versão</h4>
      {!variants && !historyError && <p role="status">Carregando…</p>}
      {variants?.length === 0 && <p>Nenhuma ainda.</p>}
      {variants?.map(({ manifest, manifestSha256 }) => {
        const files = API + path + '/' + manifest.id + '/files/'
        const cover = manifest.files.find(file => file.path === 'thumbnail.png')
        return <details key={manifest.id}>
          <summary>{manifest.plan.editorial.account} · {manifest.plan.editorial.title}</summary>
          <p>{new Date(manifest.approval.approvedAt).toLocaleString('pt-BR')} · {manifest.videoMode === 'byte-copy' ?
            'Cópia igual ao vídeo aprovado' : 'Mesma imagem e mesmo som, com os textos gravados'}</p>
          <VariantFields plan={manifest.plan} version={revision.revision.number} />
          {cover && <img src={files + cover.path} alt="Capa" loading="lazy" />}
          <div className="sequence-variant-links">
            <a href={files + 'video.mp4?download=true'} download>Baixar o vídeo</a>
            <a href={files + 'manifest.json?download=true'} download>Baixar a ficha</a>
            {cover && <a href={files + cover.path + '?download=true'} download>Baixar a capa</a>}
          </div>
          <details className="technical"><summary>Detalhes técnicos</summary><p>SHA-256 da ficha <code>{manifestSha256}</code></p></details>
        </details>
      })}
      {historyError && <p role="alert">{historyError}</p>}
      {(nextOffset !== null || historyError) && <button className="secondary" type="button" disabled={paging}
        onClick={() => void loadHistory(nextOffset ?? 0)}>{paging ? 'Carregando…' : 'Mostrar mais'}</button>}
    </div>
  </section>
}

function TextField({ label, name, max, multiline, required, placeholder }: {
  label: string; name: string; max: number; multiline?: boolean; required?: boolean; placeholder?: string
}) {
  return <label>{label}
    {multiline ? <textarea name={name} maxLength={max} required={required} rows={2} /> :
      <input name={name} maxLength={max} required={required} placeholder={placeholder} />}
  </label>
}

function VariantFields({ plan, version }: { plan: VariantPlan; version: number }) {
  const { editorial, movie, mp4Tags } = plan
  const labels = [
    ['Conta', editorial.account], ['Público', editorial.audience], ['Abertura', editorial.opening],
    ['Chamada', editorial.callToAction], ['Título', editorial.title], ['Descrição', editorial.description],
    ['Texto da postagem', editorial.postText], ['Idioma', editorial.language], ['Autoria', editorial.author],
    ['Créditos', editorial.credits.join('\n')],
    ['Capa', editorial.coverFrame == null ? undefined : clockText(editorial.coverFrame)],
  ]
  return <>
    <p>v{version} · {sourceLabel(movie)} · {lengthText(plan.durationFrames)}</p>
    <details className="technical"><summary>Detalhes técnicos</summary><p>SHA-256 do vídeo aprovado <code>{movie.artifact.sha256}</code></p></details>
    <dl className="sequence-variant-values">
      {labels.filter(([, value]) => value).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
    </dl>
    {!!plan.brollCredits?.length && <details className="finish-details">
      <summary>Créditos do B-roll</summary>
      {plan.brollCredits.map(asset => <div key={asset.id}>
        <strong>{asset.credit.title}</strong><AssetCredits credit={asset.credit} />
      </div>)}
    </details>}
    <h5>Gravado dentro do arquivo</h5>
    {Object.keys(mp4Tags).length ? <dl className="sequence-variant-values">
      {(Object.entries(mp4Tags) as [Tag, string][]).map(([key, value]) => <div key={key}>
        <dt>{tagLabels[key]} <code>{key}</code></dt><dd>{value}</dd>
      </div>)}
    </dl> : <p>Nada foi acrescentado ao arquivo.</p>}
  </>
}
