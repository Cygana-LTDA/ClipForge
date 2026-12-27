import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { downloadAuthorizationTypes } from './downloadBatchApi'
import { projectPath } from '../shared/navigation'
import { request } from '../shared/projectMedia'
import type { Project } from '../shared/projectMedia'

/** Uses a video where it is on this computer (docs/index.html#fonte-local). */
export default function LocalSourceForm({ onVideoAvailable }: { onVideoAvailable: () => void | Promise<void> }) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState<Project | null>(null)
  // Kept while the fields are the same, so sending twice after a failed answer makes one project.
  const requestId = useRef('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    setSaving(true)
    setError('')
    setCreated(null)
    requestId.current ||= crypto.randomUUID()
    try {
      const project = await request<Project>('/projects/local', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
          requestId: requestId.current, path: data.get('path'), name: data.get('name') || null,
          authorizationConfirmed: data.get('authorized') === 'on', authorizationType: data.get('authorizationType'),
        }),
      })
      requestId.current = ''
      setCreated(project)
      form.reset()
      await onVideoAvailable()
    } catch (reason) {
      // The API names its own field first, which means nothing on this screen.
      setError((reason as Error).message.replace(/^\w+: /, ''))
    } finally { setSaving(false) }
  }

  return <details className="local-source">
    <summary>Usar um vídeo deste computador sem copiar</summary>
    <form onSubmit={event => void submit(event)} onChange={() => { requestId.current = '' }}>
      <p>Para lives longas. O ClipForge só lê o arquivo onde ele está. Se você mover ou apagar o arquivo, o projeto para de funcionar.</p>
      <label>Caminho completo do arquivo
        <input name="path" required maxLength={1000} disabled={saving} placeholder="D:\Lives\gravacao.mkv" spellCheck={false} />
      </label>
      <label>Nome do projeto (opcional)<input name="name" maxLength={200} disabled={saving} /></label>
      <label>Tipo de autorização
        <select name="authorizationType" disabled={saving}>{downloadAuthorizationTypes.map(type => <option key={type}>{type}</option>)}</select>
      </label>
      <label className="local-import-authorization"><input name="authorized" type="checkbox" required disabled={saving} />Autorização confirmada</label>
      <button type="submit" className="primary" disabled={saving}>{saving ? 'Lendo o arquivo…' : 'Criar projeto'}</button>
      {error && <p role="alert" className="import-error">{error}</p>}
    </form>
    {created && <p role="status">Projeto «{created.name}» criado. <a href={projectPath(created.id)}>Abrir na edição</a></p>}
  </details>
}
