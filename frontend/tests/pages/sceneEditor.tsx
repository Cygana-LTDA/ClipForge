/** The list and the editor of the scenes of the Studio, over a document that `window.doc` gives and takes (tests/sceneEditor.test.ts). */
import { useLayoutEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import type { AnimationManifest, CatalogEntry } from '@clipforge/animation'
import type { Obj } from '../../src/animation/documentModel'
import type { FieldContext } from '../../src/animation/PropsForm'
import SceneEditor from '../../src/animation/SceneEditor'
import SceneList from '../../src/animation/SceneList'
import { frameFormat } from '../../src/shared/frameFormats'
import '../../src/index.css'

declare global { interface Window { ready?: boolean; doc: Obj; show: (doc: Obj) => void; asked: string[]; confirm: (question?: string) => boolean } }
window.asked = []
window.confirm = question => { window.asked.push(question ?? ''); return true }
/** An entry with one text, enough for a scene to have a template and layers. */
const entry = (id: string, version: number, prop: string) => ({ id, version, name: id, description: '', durationRule: { kind: 'range', minFrames: 1, maxFrames: 900 }, constraints: { sizes: [{ width: 1080, height: 1920 }] },
  props: { [prop]: { type: 'text', required: true, maxChars: 40, maxLines: 2 } } }) as unknown as CatalogEntry
const catalog = { templates: [entry('basic.title-card', 1, 'title'), entry('data-sound.metric', 4, 'label')], elements: [entry('basic.text', 1, 'text')] } as unknown as AnimationManifest
const context: FieldContext = { dataIds: ['serie'], brandColors: {}, issuesAt: () => [], issuesUnder: () => [] }
const sheet = { size: { width: 1080, height: 1920 }, over: null, below: null, editing: null, onEditing: () => {}, onView: () => {} }

function Scenes() {
  const [doc, setDoc] = useState<Obj>({ scenes: [] })
  useLayoutEffect(() => { Object.assign(window, { doc, show: setDoc }) }, [doc])
  const edit = (change: (doc: Obj) => void) => setDoc(current => { const next = structuredClone(current); change(next); return next })
  const scenes = doc.scenes as unknown[]
  return <>
    <SceneList scenes={scenes} selected={0} composition={null} issues={[]} templates={catalog.templates} onSelect={() => {}} onSelected={() => {}} onEdit={edit} />
    {scenes.length > 0 && <SceneEditor doc={doc} index={0} manifest={catalog} format={frameFormat()} context={context} onEdit={edit} preview={{ composition: null, frame: 0, onSeek: () => {}, sheet }} />}
  </>
}
createRoot(document.getElementById('root')!).render(<Scenes />)
window.ready = true
