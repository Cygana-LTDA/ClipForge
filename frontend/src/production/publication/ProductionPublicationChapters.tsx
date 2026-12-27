import { useEffect, useRef } from 'react'
import type { PublicationChapter, PublicationDocument, ScriptPlace } from './productionPublicationApi'
import { addChapter, chapterPlaces, maximumChapters, moveChapter } from './publicationChapters'

/** Chapter list of the editorial draft. A chapter points at a paragraph; its time comes from the approved video. */
export default function PublicationChapters({ chapters, places, language, onChange }: {
  chapters: PublicationChapter[]; places: ScriptPlace[]; language: PublicationDocument['language'];
  onChange: (chapters: PublicationChapter[]) => void;
}) {
  const list = useRef<HTMLFieldSetElement>(null)
  // A moved chapter changes place in the list and is drawn again; keep the keyboard on the chapter the person was editing.
  const focus = useRef<string | null>(null)
  useEffect(() => {
    if (!focus.current) return
    list.current?.querySelector<HTMLElement>(focus.current)?.focus()
    focus.current = null
  }, [chapters])

  function add() {
    const result = addChapter(chapters, places)
    if (result.added) focus.current = `[data-chapter-title="${result.added}"]`
    onChange(result.chapters)
  }

  return <fieldset className="production-publication-chapters" ref={list}>
    <legend>Capítulos (opcional)</legend>
    <p>Cada capítulo começa num parágrafo do roteiro, na ordem do roteiro. O tempo sai do vídeo aprovado.</p>
    {chapters.length > 0 && <ol className="production-media-list">{chapters.map((chapter, index) => <li className="production-media-item" key={chapter.paragraphId}>
      <label>Capítulo {index + 1}
        <input value={chapter.title} required maxLength={100} lang={language} data-chapter-title={chapter.paragraphId}
          onChange={event => onChange(chapters.map((item, position) => position === index ? { ...item, title: event.target.value } : item))} />
      </label>
      <label>Começa em
        <select value={chapter.paragraphId} aria-label={`Capítulo ${index + 1} começa em`} data-chapter-place={chapter.paragraphId} onChange={event => {
          focus.current = `[data-chapter-place="${event.target.value}"]`
          onChange(moveChapter(chapters, places, index, event.target.value))
        }}>
          {chapterPlaces(chapters, places, index).map(place => <option key={place.paragraphId} value={place.paragraphId}>
            {places.indexOf(place) + 1} · {place.sectionTitle} · {place.excerpt}</option>)}
        </select>
      </label>
      <button className="production-button is-danger" type="button" aria-label={`Apagar capítulo ${index + 1}`} onClick={() => {
        focus.current = '[data-chapter-add]'
        onChange(chapters.filter((_, position) => position !== index))
      }}>Apagar capítulo</button>
    </li>)}</ol>}
    <button className="production-button" type="button" data-chapter-add disabled={chapters.length >= maximumChapters || !chapterPlaces(chapters, places).length}
      onClick={add}>Criar capítulo</button>
  </fieldset>
}
