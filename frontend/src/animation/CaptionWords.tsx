import { useState } from 'react'
import type { ResolvedWord } from '@clipforge/animation'
import { MAX_CAPTION_FIX_TEXT } from '../../../animation/src/validate/caption-fixes.ts'
import { captionFixes, setCaptionFix } from './documentModel'
import type { Obj } from './documentModel'

/** Words shown at a time: a narration has thousands. */
const SHOWN = 16

/**
 * What the caption writes for each word (`audio.narration.captionFixes`, docs/index.html#animacao-legendas). Only the
 * text changes: the time of the word is the one of the transcript, and no audio is made.
 */
export default function CaptionWords({ doc, words, frame, onEdit, onSeek }: {
  doc: Obj; words: readonly ResolvedWord[] | null | undefined; frame: number; onEdit: (change: (doc: Obj) => void) => void; onSeek: (frame: number) => void
}) {
  const [search, setSearch] = useState('')
  const fixes = captionFixes(doc)
  const wanted = search.trim().toLocaleLowerCase('pt-BR')
  const near = Math.max(0, (words ?? []).findIndex(word => word.endFrame > frame) - 3)
  const shown = wanted ? (words ?? []).filter(word => word.text.toLocaleLowerCase('pt-BR').includes(wanted)).slice(0, SHOWN) : (words ?? []).slice(near, near + SHOWN)

  return <div className="animation-field">
    <span className="animation-field-label">Palavras da legenda</span>
    <p className="animation-muted">Corrija ou esconda uma palavra só na legenda: o som e o tempo dela não mudam. A prévia acompanha depois de "Validar na API". {fixes.size ? `${fixes.size} corrigida(s).` : ''}</p>
    {!words?.length ? <p className="animation-muted">As palavras aparecem depois de "Validar na API", com o documento válido.</p> : <>
      <input type="search" value={search} placeholder="Procurar palavra" aria-label="Procurar palavra da legenda" onChange={event => setSearch(event.target.value)} />
      <ul className="animation-caption-words">
        {shown.map(word => {
          const fix = fixes.get(word.index)
          const hidden = fix === null
          return <li key={word.index}>
            <button type="button" className="animation-link" title="Ir para a palavra" onClick={() => onSeek(word.startFrame)}>{word.index}</button>
            <input key={`${word.index}:${String(fix)}:${word.text}`} type="text" maxLength={MAX_CAPTION_FIX_TEXT} disabled={hidden} aria-label={`Palavra ${word.index} na legenda`}
              defaultValue={hidden ? '(escondida)' : fix ?? word.text} onBlur={event => {
                const text = event.target.value.trim()
                if (text && text !== (fix ?? word.text)) onEdit(target => setCaptionFix(target, word.index, text))
                else event.target.value = hidden ? '(escondida)' : fix ?? word.text
              }} />
            {fix === undefined
              ? <button type="button" onClick={() => onEdit(target => setCaptionFix(target, word.index, null))}>Esconder</button>
              : <button type="button" onClick={() => onEdit(target => setCaptionFix(target, word.index, undefined))}>Voltar ao que foi ouvido</button>}
          </li>
        })}
      </ul>
      {!shown.length && <p className="animation-muted">Nenhuma palavra com esse texto.</p>}
    </>}
  </div>
}
