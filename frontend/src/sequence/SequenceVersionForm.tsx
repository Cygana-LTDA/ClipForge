import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import Problem from './base/Problem'
import { readLocation, workWaits } from '../shared/navigation'
import { isRefusal, request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { SegmentInput, SequenceDocument, SequenceRevision } from './base/sequenceAssembly'
import type { RecordActivity } from '../shared/editorActivity'
import SequenceCutVersions from './options/SequenceCutVersions'
import SequencePictureFit from './base/SequencePictureFit'
import { formatLabel } from '../animation/documentFormat'
import { DEFAULT_FRAME_FORMAT, frameFormat } from '../shared/frameFormats'
import type { FrameFormatName } from '../shared/frameFormats'
import { formatUses, offeredFormats, pictureChoices, pictureKey } from './base/sequenceFormat'
import type { CapabilitiesState } from './base/useSequenceScreen'
import { editSelection, showVersion } from './sequenceVersions'

type DraftSegment = SegmentInput & { label: string }

export default function SequenceVersionForm({ path, projectId, current, clips, capabilities, document, onActivity, onSaved }: {
  path: string; projectId: string; current: string | null; clips: Clip[]; capabilities: CapabilitiesState; document?: SequenceDocument; onActivity: RecordActivity; onSaved: () => Promise<void>
}) {
  // What nobody chose here follows the version, and what the person changed stays when another one arrives.
  const [picked, setPicked] = useState<{ mode?: string; draft?: DraftSegment[]; picture?: string }>({})
  const pick = (choice: typeof picked) => setPicked(before => ({ ...before, ...choice }))
  const mode = picked.mode ?? (document?.segments[0]?.editRevisionId ? 'clips' : 'original')
  const draft: DraftSegment[] = picked.draft ?? document?.segments.filter(segment => segment.editRevisionId) ?? []
  const [clipId, setClipId] = useState('')
  const [format, setFormat] = useState<FrameFormatName>(DEFAULT_FRAME_FORMAT)
  const savedPicture = pictureKey(document?.original)
  const picture = picked.picture ?? savedPicture
  // Only the API knows how the recording is seen. When it could not say, a first version asks after its refusal, which has the numbers.
  const [refused, setRefused] = useState(false)
  const recording = capabilities.value?.formats?.original.recording
  const asked = refused || recording?.asks
  const pictures = (document?.format ?? format) === 'horizontal' ? pictureChoices(capabilities.value?.formats) : []
  const original = picture !== savedPicture && pictures.find(item => item.key === picture)?.value
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const newId = useRef<string | null>(null)
  const lastRequest = useRef<{ content: string; id: string } | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = String(new FormData(event.currentTarget).get('versionName') ?? '').trim()
    if (!name) { setFailure('Dê um nome a esta versão.'); return }
    if (workWaits()) { setFailure('Há mudanças que esperam na montagem atual. Aplique ou tire essas mudanças antes de começar outra.'); return }
    const originalId = document?.segments.find(segment => !segment.editRevisionId)?.id ?? (newId.current ??= crypto.randomUUID())
    const segments: SegmentInput[] = mode === 'clips'
      ? draft.map(({ id, editRevisionId }) => ({ id, editRevisionId })) : [{ id: originalId, editRevisionId: null }]
    // Only the first version chooses, and the vertical is what the API makes when nothing is said.
    const body = { expectedCurrentRevisionId: current, name, segments, ...(!document && format !== DEFAULT_FRAME_FORMAT && { format }),
      ...(original && { original }) }
    const content = JSON.stringify(body)
    if (lastRequest.current?.content !== content) lastRequest.current = { content, id: crypto.randomUUID() }
    setFailure('')
    setBusy(true)
    const from = readLocation()
    try {
      const saved = await request<SequenceRevision>(path + '/revisions', editSelection('POST', { ...body, requestId: lastRequest.current.id }))
      onActivity('command', 'save-version', current)
      await onSaved()
      showVersion(projectId, saved.revision.id, from)
    } catch (reason) {
      if (isRefusal(reason)) { onActivity('refusal', 'save-version', current); setRefused(true) }
      setFailure((reason as Error).message)
    }
    finally { setBusy(false) }
  }

  return <form className="sequence-form" onSubmit={submit}>
    <fieldset disabled={busy}>
      <label>Nome da versão<input name="versionName" required maxLength={120} /></label>
      {document ? <p>Formato {formatLabel(frameFormat(document.format))}, escolhido na primeira versão. Para o outro, use outro projeto.</p> :
        <FormatChoice capabilities={capabilities} value={format} onChange={setFormat} />}
      <label>O que entra<select value={mode} onChange={event => pick({ mode: event.target.value })}>
        <option value="original">A gravação inteira</option><option value="clips" disabled={!clips.length}>Cortes que você já fez</option>
      </select></label>
      {mode === 'clips' && <>
        <label>Qual corte<select value={clipId} onChange={event => setClipId(event.target.value)}>
          <option value="">Escolha um corte</option>
          {clips.map(clip => <option value={clip.id} key={clip.id}>{clip.sequenceNumber} · {clip.title}</option>)}
        </select></label>
        {clipId && <SequenceCutVersions key={clipId} clipId={clipId} canAdd={draft.length < 50} onAdd={revision => {
          const title = clips.find(clip => clip.id === clipId)?.title ?? ''
          pick({ mode, draft: [...draft, { id: crypto.randomUUID(), editRevisionId: revision.id, label: `${title} · v${revision.revisionNumber}` }] })
        }} />}
        {draft.length > 0 && <ol className="sequence-draft" aria-label="Ordem dos cortes na nova versão">
          {draft.map((segment, index) => <li key={segment.id}>
            <span>{segment.label}</span>
            <button type="button" className="mini-button" aria-label={`Remover trecho ${index + 1} da nova versão`}
              onClick={() => pick({ mode, draft: draft.filter(candidate => candidate.id !== segment.id) })}>Remover</button>
          </li>)}
        </ol>}
      </>}
      {pictures.length > 0 && (document || asked) && <SequencePictureFit label="Gravação que não tem a forma da tela"
        none={savedPicture ? 'Deixar como está' : 'Sem escolha'} choices={pictures} value={picture} onChange={next => pick({ picture: next })} />}
      <button type="submit" className="primary" disabled={mode === 'clips' && !draft.length}>Gravar esta versão</button>
    </fieldset>
    {busy && <p role="status">Conferindo a gravação e gravando a versão…</p>}
    {failure && <Problem>{failure}</Problem>}
  </form>
}

/** The screen of a new sequence. It starts on the vertical, as every sequence was before there was a choice. */
function FormatChoice({ capabilities: { value, error, reload }, value: chosen, onChange }: {
  capabilities: CapabilitiesState; value: FrameFormatName; onChange: (format: FrameFormatName) => void
}) {
  return <fieldset className="sequence-formats">
    <legend>Formato</legend>
    {offeredFormats(value?.formats).map(item => <label key={item.name} className="sequence-format">
      <input type="radio" name="sequence-format" value={item.name} checked={chosen === item.name} onChange={() => onChange(item.name)} />
      <span className="sequence-format-shape" data-format={item.name} aria-hidden="true" />
      <span><strong>{formatLabel(item)}</strong><small>{formatUses[item.name]}</small></span>
    </label>)}
    {!value && !error && <p role="status">Carregando os outros formatos…</p>}
    {error && <div className="assembly-actions"><p role="alert">Não foi possível ler os outros formatos. {error}</p>
      <button type="button" className="secondary" onClick={reload}>Tentar de novo</button></div>}
    <p>O formato fica fixo depois da primeira versão.</p>
  </fieldset>
}
