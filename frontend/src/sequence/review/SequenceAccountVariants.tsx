import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API, request } from '../../shared/projectMedia'
import type { BrollAsset, SequenceRevision } from '../base/sequenceAssembly'
import { AssetCredits } from '../base/SequenceAssetImport'
import { jsonPost } from '../base/sequenceReviewApi'
import type { ReviewJob } from '../base/sequenceReviewApi'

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
  return (source.kind === 'export' ? 'Exportação MP4' : 'MP4 com ajuste de nível') + ' · ' + source.jobId.slice(0, 8)
}

export default function SequenceAccountVariants({ path, reviewsPath, revision, jobs }: {
  path: string; reviewsPath: string; revision: SequenceRevision; jobs: ReviewJob[]
}) {
  const id = useId()
  const resultRef = useRef<HTMLElement>(null)
  const operation = useRef<AbortController | null>(null)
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
    if (!source || operation.current) return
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
    if (!draft || !approved || operation.current) return
    await run('export', async signal => {
      const output = await request<Variant>(path, { ...jsonPost({
        ...draft.input, approved: true, previewSha256: draft.preview.previewSha256,
      }), signal })
      const alreadyListed = variants?.some(item => item.manifest.id === output.manifest.id) ?? false
      setVariants(items => [output, ...(items ?? []).filter(item => item.manifest.id !== output.manifest.id)])
      if (!alreadyListed) setNextOffset(offset => offset === null ? null : offset + 1)
      setDraft(null)
      setApproved(false)
      setMessage('Variante disponível para baixar no histórico.')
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
      if (controller.signal.aborted) setMessage(action === 'preview' ? 'Prévia interrompida.' :
        'Exportação interrompida. A mesma prévia pode ser confirmada novamente.')
      else setFailure((error as Error).message)
    } finally { operation.current = null; setPending(null) }
  }

  async function loadHistory(offset: number) {
    setPaging(true)
    setHistoryError('')
    try {
      const page = await request<VariantPage>(path + '?offset=' + offset)
      setVariants(items => offset === 0 ? page.items : [...(items ?? []),
        ...page.items.filter(item => !items?.some(previous => previous.manifest.id === item.manifest.id))])
      setNextOffset(page.nextOffset)
    } catch (error) { setHistoryError((error as Error).message) }
    finally { setPaging(false) }
  }

  return <details className="sequence-variants">
    <summary>Variantes por conta</summary>
    {!sources.length ? <p>Gere um MP4 em Prévia e QC para preparar uma variante desta revisão.</p> :
      <form className="sequence-form" onSubmit={event => void preview(event)} onChange={invalidate}>
        <fieldset className="sequence-variant-fields" disabled={pending !== null}>
          <label>MP4 desta revisão
            <select required value={sourceId} onChange={event => setSourceId(event.target.value)}>
              <option value="">Escolha um MP4 para revisar</option>
              {sources.map(item => <option key={item.jobId} value={item.jobId}>{sourceLabel(item)}</option>)}
            </select>
          </label>
          {source && <video key={source.jobId} controls preload="none" src={movieUrl(reviewsPath, source)} aria-label="MP4 selecionado" />}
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
          <label>Quadro da capa PNG, começando em 0
            <input name="coverFrame" type="number" min={0} max={revision.document.durationFrames - 1} step={1} />
          </label>
          <fieldset className="sequence-variant-tags">
            <legend>Tags públicas para gravar no MP4</legend>
            {Object.entries(tagLabels).map(([key, label]) => <label className="sequence-variant-check" key={key}>
              <input type="checkbox" name="tag" value={key} />{label}
            </label>)}
          </fieldset>
          <button type="submit" disabled={!source}>Revisar variante e tags</button>
        </fieldset>
      </form>}
    {draft && <section ref={resultRef} tabIndex={-1} aria-labelledby={id} className="sequence-variant-preview">
      <h4 id={id}>Prévia da variante</h4>
      <VariantFields plan={draft.preview.plan} version={revision.revision.number} />
      <form onSubmit={event => void confirm(event)}>
        <label className="sequence-variant-check">
          <input type="checkbox" checked={approved} onChange={event => setApproved(event.target.checked)} disabled={pending !== null} />
          Aprovo esta revisão e este MP4 para a conta selecionada.
        </label>
        <button type="submit" disabled={!approved || pending !== null}>Exportar variante local</button>
      </form>
    </section>}
    {pending && <div className="sequence-feedback">
      <p role="status">{pending === 'preview' ? 'Verificando o MP4…' : 'Preparando e verificando os arquivos locais…'}</p>
      <button className="secondary" type="button" onClick={() => operation.current?.abort()}>Cancelar solicitação</button>
    </div>}
    {failure && <p role="alert">{failure}</p>}
    {message && <p role="status">{message}</p>}
    <div className="sequence-variant-history">
      <h4>Histórico de variantes desta revisão</h4>
      {!variants && !historyError && <p role="status">Carregando histórico…</p>}
      {variants?.length === 0 && <p>Nenhuma variante confirmada.</p>}
      {variants?.map(({ manifest, manifestSha256 }) => {
        const files = API + path + '/' + manifest.id + '/files/'
        const cover = manifest.files.find(file => file.path === 'thumbnail.png')
        return <details key={manifest.id}>
          <summary>{manifest.plan.editorial.account} · {manifest.plan.editorial.title}</summary>
          <p>{new Date(manifest.approval.approvedAt).toLocaleString('pt-BR')} · {manifest.videoMode === 'byte-copy' ?
            'Cópia integral do MP4 aprovado' : 'Tags verificadas e streams preservados'}</p>
          <VariantFields plan={manifest.plan} version={revision.revision.number} />
          {cover && <img src={files + cover.path} alt="Capa da variante" loading="lazy" />}
          <div className="sequence-variant-links">
            <a href={files + 'video.mp4?download=true'} download>Baixar MP4 da variante</a>
            <a href={files + 'manifest.json?download=true'} download>Baixar ficha e manifesto</a>
            {cover && <a href={files + cover.path + '?download=true'} download>Baixar capa</a>}
          </div>
          <p>SHA-256 do manifesto <code>{manifestSha256}</code></p>
        </details>
      })}
      {historyError && <p role="alert">{historyError}</p>}
      {(nextOffset !== null || historyError) && <button className="secondary" type="button" disabled={paging}
        onClick={() => void loadHistory(nextOffset ?? 0)}>{paging ? 'Carregando…' : 'Carregar histórico'}</button>}
    </div>
  </details>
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
    ['Quadro da capa', editorial.coverFrame?.toString()],
  ]
  return <>
    <p>Revisão v{version} · {sourceLabel(movie)} · {plan.durationFrames} quadros</p>
    <p>SHA-256 do MP4 aprovado <code>{movie.artifact.sha256}</code></p>
    <dl className="sequence-variant-values">
      {labels.filter(([, value]) => value).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
    </dl>
    {!!plan.brollCredits?.length && <details className="finish-details">
      <summary>Créditos vinculados ao B-roll</summary>
      {plan.brollCredits.map(asset => <div key={asset.id}>
        <strong>{asset.credit.title}</strong><AssetCredits credit={asset.credit} />
      </div>)}
    </details>}
    <h5>Tags gravadas no MP4</h5>
    {Object.keys(mp4Tags).length ? <dl className="sequence-variant-values">
      {(Object.entries(mp4Tags) as [Tag, string][]).map(([key, value]) => <div key={key}>
        <dt>{tagLabels[key]} <code>{key}</code></dt><dd>{value}</dd>
      </div>)}
    </dl> : <p>Cópia integral do arquivo aprovado, sem inclusão de tags.</p>}
  </>
}
