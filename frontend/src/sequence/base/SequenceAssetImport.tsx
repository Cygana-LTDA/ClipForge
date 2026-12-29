import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import Problem from './Problem'
import { request } from '../../shared/projectMedia'

/** Credit of an authorized file, the same for an image, a video and a music. */
export type AssetCredit = { title: string; creator: string; license: string; authorization: string; accessedAt: string
  restrictions: string | null; sourceUrl: string | null; licenseUrl: string | null; reviewFlags: string[] }

export function AssetCredits({ credit }: { credit: AssetCredit }) {
  return <dl className="sequence-times">
    <div><dt>Autoria</dt><dd>{credit.creator}</dd></div>
    <div><dt>Licença</dt><dd>{credit.license}</dd></div>
    <div><dt>Autorização</dt><dd>{credit.authorization}</dd></div>
    <div><dt>Data da consulta</dt><dd>{credit.accessedAt}</dd></div>
    {credit.sourceUrl && <div><dt>Origem</dt><dd><a href={credit.sourceUrl} target="_blank" rel="noreferrer">Consultar origem</a></dd></div>}
    {credit.licenseUrl && <div><dt>Licença na origem</dt><dd><a href={credit.licenseUrl} target="_blank" rel="noreferrer">Consultar licença</a></dd></div>}
    {credit.restrictions && <div><dt>Restrições</dt><dd>{credit.restrictions}</dd></div>}
    {credit.reviewFlags.length > 0 && <div><dt>Alertas de uso</dt><dd>{credit.reviewFlags.map(flag =>
      ({ brand: 'Marca', identifiable_person: 'Pessoa identificável', sensitive: 'Conteúdo sensível' })[flag] ?? flag).join(', ')}</dd></div>}
  </dl>
}

/** Brings a file of this computer into a catalog of the project. The API refuses it without a license or an authorization. */
export default function SequenceAssetImport<T extends { credit: AssetCredit }>({ catalog, fileLabel, titleLabel, accept, onImported }: {
  catalog: string; fileLabel: string; titleLabel: string; accept: string; onImported: (asset: T) => void
}) {
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [today] = useState(() => new Date().toISOString().slice(0, 10))
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (uploading) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const body = new FormData()
    const file = fields.get('file')
    if (!(file instanceof File) || file.size === 0) return
    const optional = (name: string) => String(fields.get(name) ?? '').trim() || undefined
    body.set('file', file)
    body.set('metadata', JSON.stringify({
      title: fields.get('title'), creator: fields.get('creator'), license: fields.get('license'),
      authorization: fields.get('authorization'), accessedAt: fields.get('accessedAt'),
      authorized: fields.has('authorized'), sourceUrl: optional('sourceUrl'), licenseUrl: optional('licenseUrl'),
      restrictions: optional('restrictions'),
    }))
    const controller = new AbortController()
    pending.current = controller
    setUploading(true)
    setError('')
    setNotice('')
    try {
      const result = await request<T>(catalog, { method: 'POST', body, signal: controller.signal })
      if (controller.signal.aborted) return
      onImported(result)
      setNotice(`${result.credit.title} está no projeto.`)
      form.reset()
    } catch (reason) {
      if (!controller.signal.aborted) setError((reason as Error).message)
    } finally {
      if (pending.current === controller) {
        pending.current = null
        if (!controller.signal.aborted) setUploading(false)
      }
    }
  }

  return <>
    <details className="finish-details">
      <summary>Trazer um arquivo deste computador</summary>
      <form className="sequence-form" onSubmit={upload}>
        <fieldset disabled={uploading}>
          <label>{fileLabel}<input name="file" type="file" accept={accept} required /></label>
          <div className="assembly-pair">
            <label>{titleLabel}<input name="title" maxLength={200} required /></label>
            <label>Autor ou responsável<input name="creator" maxLength={200} required /></label>
            <label>Licença ou permissão<input name="license" maxLength={300} required /></label>
            <label>Data da consulta<input name="accessedAt" type="date" defaultValue={today} required /></label>
          </div>
          <label>Registro da autorização<textarea name="authorization" maxLength={1000} rows={2} required /></label>
          <label>Restrições de uso<textarea name="restrictions" maxLength={1000} rows={2} /></label>
          <div className="assembly-pair">
            <label>Endereço de onde veio<input name="sourceUrl" type="url" maxLength={2048} /></label>
            <label>Endereço da licença<input name="licenseUrl" type="url" maxLength={2048} /></label>
          </div>
          <label className="assembly-check"><input name="authorized" type="checkbox" required />Confirmo a autorização para usar este arquivo</label>
          <button type="submit" className="secondary">Trazer para o projeto</button>
        </fieldset>
      </form>
      {uploading && <button type="button" className="secondary" onClick={() => {
        pending.current?.abort()
        setUploading(false)
        setNotice('Cancelado.')
      }}>Cancelar</button>}
    </details>
    {uploading && <p role="status">Copiando e conferindo o arquivo…</p>}
    {notice && <p role="status">{notice}</p>}
    {error && <Problem>{error}</Problem>}
  </>
}
