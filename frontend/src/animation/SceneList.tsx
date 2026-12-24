import { memo, useLayoutEffect, useMemo, useRef } from 'react'
import type { CatalogEntry, ResolvedComposition, ValidationIssue } from '@clipforge/animation'
import { asArr, asObj, findEntry, newId, timingLabel, uniqueSceneName } from './documentModel'
import type { Obj } from './documentModel'

type Props = {
  /** Scenes of the document in the editor, as written. */
  scenes: unknown[]
  selected: number
  composition: ResolvedComposition | null
  issues: ValidationIssue[]
  templates: readonly CatalogEntry[]
  /** The user chose a scene: the editor opens it and the preview goes to it. */
  onSelect: (index: number) => void
  /** The selection follows a scene that moved, or the copy just made. */
  onSelected: (index: number) => void
  onEdit: (change: (doc: Obj) => void) => void
}

/** Memoized: a horizontal animation may have hundreds of scenes, and the workspace draws again at every seek. */
export default memo(function SceneList({ scenes, selected, composition, issues, templates, onSelect, onSelected, onEdit }: Props) {
  const list = useRef<HTMLOListElement>(null)
  // Only the list moves (scrollIntoView would also move the page).
  useLayoutEffect(() => {
    const element = list.current
    const item = element?.querySelector<HTMLElement>('[aria-current="true"]')
    if (!element || !item) return
    const box = element.getBoundingClientRect()
    const row = item.getBoundingClientRect()
    if (row.top < box.top) element.scrollTop -= box.top - row.top
    else if (row.bottom > box.bottom) element.scrollTop += Math.min(row.bottom - box.bottom, row.top - box.top)
  }, [selected, scenes.length])

  const resolvedById = useMemo(() => new Map<unknown, ResolvedComposition['scenes'][number]>(composition?.scenes.map(scene => [scene.id, scene])), [composition])
  const errorsByScene = useMemo(() => {
    const counts = new Map<number, number>()
    for (const issue of issues) {
      const index = issue.severity === 'error' ? /^\/scenes\/(\d+)\//.exec(issue.path)?.[1] : undefined
      if (index !== undefined) counts.set(Number(index), (counts.get(Number(index)) ?? 0) + 1)
    }
    return counts
  }, [issues])

  function moveScene(from: number, to: number) {
    onEdit(next => {
      const list = asArr(next.scenes)
      const [item] = list.splice(from, 1)
      list.splice(to, 0, item)
    })
    onSelected(to)
  }

  function duplicateScene(index: number) {
    onEdit(next => {
      const list = asArr(next.scenes)
      const copy = structuredClone(asObj(list[index]))
      copy.id = newId()
      copy.name = uniqueSceneName(next, String(copy.name ?? 'Cena') + ' (cópia)')
      if (Array.isArray(copy.layers)) copy.layers = copy.layers.map(layer => ({ ...asObj(layer), id: newId() }))
      list.splice(index + 1, 0, copy)
    })
    onSelected(index + 1)
  }

  function removeScene(index: number) {
    const name = String(asObj(scenes[index]).name ?? 'cena ' + (index + 1))
    if (!window.confirm('Remover a cena "' + name + '"?')) return
    onEdit(next => { next.scenes = asArr(next.scenes).filter((_, i) => i !== index) })
    onSelected(Math.max(0, index - 1))
  }

  return <ol className="animation-scenes" ref={list}>
    {scenes.map((raw, index) => {
      const scene = asObj(raw)
      const resolved = resolvedById.get(scene.id)
      const template = scene.kind === 'template' ? findEntry(templates, scene.template) : undefined
      const sceneErrors = errorsByScene.get(index) ?? 0
      return <li key={typeof scene.id === 'string' ? scene.id + index : index} aria-current={index === selected ? 'true' : undefined}>
        <button type="button" className="animation-scene-button" onClick={() => onSelect(index)}>
          <strong>{index + 1}. {typeof scene.name === 'string' && scene.name ? scene.name : '(sem nome)'}</strong>
          <span className="animation-muted">
            {scene.kind === 'template' ? template?.name ?? String(asObj(scene.template).id ?? 'template?') : asArr(scene.layers).length + ' camadas'}
            {' · '}{timingLabel(scene.timing)}
            {resolved && ' · ' + resolved.startFrame + '–' + (resolved.endFrame - 1)}
          </span>
          {sceneErrors > 0 && <span className="animation-error">{sceneErrors} {sceneErrors === 1 ? 'erro' : 'erros'}</span>}
        </button>
        <div className="animation-row">
          <button type="button" disabled={index === 0} onClick={() => moveScene(index, index - 1)} aria-label={'Subir cena ' + (index + 1)}>↑</button>
          <button type="button" disabled={index === scenes.length - 1} onClick={() => moveScene(index, index + 1)} aria-label={'Descer cena ' + (index + 1)}>↓</button>
          <button type="button" onClick={() => duplicateScene(index)}>Duplicar</button>
          <button type="button" disabled={scenes.length <= 1} onClick={() => removeScene(index)}>Remover</button>
        </div>
      </li>
    })}
  </ol>
})
