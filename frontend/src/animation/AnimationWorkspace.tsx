import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import {
  AD_FREE_AREA, CONSERVATIVE_MARGINS, DESTINATIONS, MINIMUM_MARGINS, RUNTIME_CONTRACT_VERSION, brands, buildManifest, components, elementEntries, serializeManifest, templateEntries, validateDocument,
} from '@clipforge/animation'
import type { AnimationManifest, RenderEnvironment, ResolvedComposition, ValidationContext, ValidationIssue } from '@clipforge/animation'
import AnimationPlayer, { ScaledStage } from './AnimationPlayer'
import BrandGuidePanel from './BrandGuidePanel'
import type { Guides } from './AnimationPlayer'
import { AnimationApiError, animationApi, errorText, isAbort } from './animationApi'
import type { EnvironmentReport, ProjectDetail } from './animationApi'
import type { ApplyResult } from './animationExchange'
import { compositionIssues } from './compositionIssues'
import { loadBrandFonts } from './brandFonts'
import type { FontTokens } from './brandFonts'
import Checkpoints from './Checkpoints'
import DataEditor from './DataEditor'
import ExchangePanel from './ExchangePanel'
import {
  asArr, asObj, dataIds, entryKey, findEntry, layersScene, locatePointer, newId, parseDocument, pointerSegments, serializeDocument,
  starterDocument, templateScene, timingLabel, uniqueSceneName,
} from './documentModel'
import type { Obj } from './documentModel'
import ParityCheck, { ParityOverlay } from './ParityCheck'
import { awaitsAssets } from './playerAssets'
import { usePlayerAssets, useProjectAssets } from './projectAssets'
import type { ParityMode, ParityShot } from './ParityCheck'
import type { FieldContext } from './PropsForm'
import RenderPanel from './RenderPanel'
import SceneEditor from './SceneEditor'
import ValidationPanel from './ValidationPanel'
import type { ServerCheck } from './ValidationPanel'

/** Text of a safe area, from the numbers the lint judges with. */
const margins = (area: typeof MINIMUM_MARGINS) => 'topo ' + area.top + ', base ' + area.bottom + ', esquerda ' + area.left + ', direita ' + area.right

type Catalog = { manifest: AnimationManifest; matches: boolean; missing: string[] }
type Tab = 'scene' | 'data' | 'document' | 'json' | 'exchange' | 'guide'
type Loaded = { revisionId: string | null; text: string }

/**
 * The Studio compiles the package sources; the API serves animation/dist. When
 * both describe the same catalog the Player draws what the renderer draws.
 * The comparison rebuilds the manifest from the Studio's code with the API's
 * package name/version and compares the serialized bytes.
 */
function readCatalog(text: string): Catalog {
  const manifest = JSON.parse(text) as AnimationManifest
  const local = serializeManifest(buildManifest({
    packageName: manifest.package.name,
    packageVersion: manifest.package.version,
    runtimeContractVersion: RUNTIME_CONTRACT_VERSION,
    brands,
    templates: templateEntries,
    elements: elementEntries,
  }))
  const missing = [
    ...manifest.templates.filter(entry => !components.templates[entryKey(entry)]).map(entry => 'template ' + entryKey(entry)),
    ...manifest.elements.filter(entry => !components.elements[entryKey(entry)]).map(entry => 'elemento ' + entryKey(entry)),
  ]
  return { manifest, matches: local === text, missing }
}

const tabLabels: Record<Tab, string> = { scene: 'Cena', data: 'Dados', document: 'Documento', json: 'JSON', exchange: 'Intercâmbio', guide: 'Guia da marca' }

export default function AnimationWorkspace({ projectId }: { projectId: string }) {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [catalogError, setCatalogError] = useState('')
  const [environment, setEnvironment] = useState<EnvironmentReport | null>(null)
  const [environmentError, setEnvironmentError] = useState('')
  const [detail, setDetail] = useState<ProjectDetail | null>(null)
  const [loadError, setLoadError] = useState('')
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [opening, setOpening] = useState('')
  const [text, setText] = useState('')
  const [sceneIndex, setSceneIndex] = useState(0)
  const [tab, setTab] = useState<Tab>('scene')
  const [frame, setFrame] = useState(0)
  const [guides, setGuides] = useState<Guides>({ minimum: true, conservative: false })
  const [fonts, setFonts] = useState<{ brand: string; attempt: number; tokens?: FontTokens; error?: string } | null>(null)
  const [fontAttempt, setFontAttempt] = useState(0)
  const [serverCheck, setServerCheck] = useState<(ServerCheck & { composition: ResolvedComposition | null }) | null>(null)
  const [checking, setChecking] = useState(false)
  const [serverError, setServerError] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveMessage, setSaveMessage] = useState<{ kind: 'ok' | 'error'; text: string; conflict?: boolean } | null>(null)
  const [shot, setShot] = useState<ParityShot | null>(null)
  const [parityMode, setParityMode] = useState<ParityMode>('side')
  const [parityOpacity, setParityOpacity] = useState(0.5)
  const [pendingFocus, setPendingFocus] = useState<{ pointer: string } | null>(null)
  const [lastGood, setLastGood] = useState<ResolvedComposition | null>(null)
  const root = useRef<HTMLDivElement>(null)
  const jsonArea = useRef<HTMLTextAreaElement>(null)

  const reloadDetail = useCallback(async (signal?: AbortSignal) => {
    const next = await animationApi.project(projectId, signal)
    setDetail(next)
    return next
  }, [projectId])

  // Manifest, environment and project are independent: each shows its own
  // state. The first document needs the manifest and the project: the current
  // revision, or a starter document for a project without revisions.
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    const catalogTask = animationApi.manifestText(signal).then(readCatalog)
    catalogTask.then(setCatalog, err => { if (!isAbort(err)) setCatalogError(errorText(err)) })
    animationApi.environment(signal)
      .then(setEnvironment)
      .catch(err => { if (!isAbort(err)) setEnvironmentError(errorText(err)) })
    const detailTask = animationApi.project(projectId, signal)
    detailTask.then(setDetail, err => { if (!isAbort(err)) setLoadError(errorText(err)) })
    void Promise.all([catalogTask, detailTask]).then(async ([first, project]) => {
      const current = project.project.currentRevisionId
      if (!current) {
        setLoaded({ revisionId: null, text: '' })
        setText(starterDocument(first.manifest))
        return
      }
      try {
        const document = await animationApi.document(projectId, current, signal)
        setLoaded({ revisionId: current, text: document })
        setText(document)
      } catch (err) {
        if (!isAbort(err)) setLoadError(errorText(err))
      }
    }, () => { /* each failure is already shown by its own handler above */ })
    return () => controller.abort()
  }, [projectId])

  const dirty = !!loaded && (loaded.revisionId === null || text !== loaded.text)
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const parsed = useMemo(() => parseDocument(text), [text])
  const deferredText = useDeferredValue(text)
  // --- Project assets (F5): the store's list feeds the local validation, the asset fields and the Player. ---
  const projectAssets = useProjectAssets(projectId)
  // Wait for the list before validating locally (an asset prop would flash props.asset.not_found); a failed list
  // still validates, with no assets, and the error is shown in the asset fields.
  const assetsForContext = useMemo(() => projectAssets.list ?? (projectAssets.error ? [] : null), [projectAssets.list, projectAssets.error])
  const context = useMemo<ValidationContext | null>(() => catalog && assetsForContext && {
    manifest: catalog.manifest,
    // Narration and transcripts live in the API; assets are the project's store
    // (same ids and kinds the API puts in its context); fonts are assumed to be
    // the manifest's (the API checks the files on disk).
    transcripts: [],
    narrations: [],
    assets: assetsForContext.map(asset => ({ assetId: asset.assetId, kind: asset.kind })),
    fonts: catalog.manifest.brands.flatMap(brand => brand.fonts.map(font => ({ file: font.file, sha256: font.sha256 }))),
  }, [catalog, assetsForContext])
  const local = useMemo(() => (context && loaded ? validateDocument(deferredText, context) : null), [context, deferredText, loaded])

  const serverComposition = serverCheck && serverCheck.text === deferredText ? serverCheck.composition : null
  const fresh = local?.valid ? local.composition ?? null : serverComposition
  // While the text is invalid the Player keeps the last valid composition
  // (stored during render, React's pattern for state derived from props).
  if (fresh && fresh !== lastGood) setLastGood(fresh)
  const composition = fresh ?? lastGood
  const stale = !fresh && !!lastGood

  const brand = catalog && composition ? catalog.manifest.brands.find(item => item.id === composition.brand) : undefined
  useEffect(() => {
    if (!brand) return
    let cancelled = false
    loadBrandFonts(brand)
      .then(tokens => { if (!cancelled) setFonts({ brand: brand.id, attempt: fontAttempt, tokens }) })
      .catch(err => { if (!cancelled) setFonts({ brand: brand.id, attempt: fontAttempt, error: errorText(err) }) })
    return () => { cancelled = true }
  }, [brand, fontAttempt])
  // Fonts of another brand or of an earlier attempt count as still loading.
  const brandFonts = brand && fonts?.brand === brand.id && fonts.attempt === fontAttempt ? fonts : null
  // Boot assets of the Player (content URLs and, for videos, the frames the API extracted with the renderer's rule).
  const playerAssets = usePlayerAssets(projectId, deferredText, local?.valid ? local.composition ?? null : null, projectAssets.list)
  const waitingAssets = useMemo(() => !!composition && !!projectAssets.list && awaitsAssets(composition, projectAssets.list, playerAssets.assets),
    [composition, projectAssets.list, playerAssets.assets])
  const environmentForPlayer = useMemo<RenderEnvironment | null>(() =>
    brand && brandFonts?.tokens && !waitingAssets ? { colors: brand.colors, fonts: brandFonts.tokens, assets: playerAssets.assets } : null, [brand, brandFonts, playerAssets.assets, waitingAssets])

  const doc = parsed.ok ? parsed.doc : null
  const scenes = doc ? asArr(doc.scenes) : []
  const selected = Math.min(sceneIndex, Math.max(0, scenes.length - 1))

  const drawingIssues = useMemo(() => (fresh ? compositionIssues(fresh) : []), [fresh])
  const issues = useMemo(() => {
    const list: ValidationIssue[] = [...(local?.issues ?? [])]
    if (serverCheck && serverCheck.text === text) list.push(...serverCheck.issues)
    list.push(...drawingIssues)
    return list
  }, [drawingIssues, local, serverCheck, text])
  const { list: assetList, error: assetError, importFile } = projectAssets
  const documentBrand = catalog?.manifest.brands.find(item => item.id === doc?.brand)
  const fieldContext = useMemo<FieldContext>(() => ({
    dataIds: doc ? dataIds(doc) : [],
    assets: { list: assetList, error: assetError, importFile },
    brandColors: documentBrand?.colors ?? {},
    brandSurfaces: documentBrand?.surfaces,
    issuesAt: pointer => {
      // Server and local issues may repeat the same (code, path): show each once.
      const seen = new Set<string>()
      return issues.filter(issue => issue.path === pointer && !seen.has(issue.code) && seen.add(issue.code))
    },
  }), [documentBrand, doc, issues, assetList, assetError, importFile])

  const edit = useCallback((change: (doc: Obj) => void) => setText(current => {
    const next = parseDocument(current)
    if (!next.ok) return current
    change(next.doc)
    return serializeDocument(next.doc)
  }), [])

  // Focus the field an issue points to, after the tab/scene switch rendered.
  useEffect(() => {
    if (!pendingFocus || !root.current) return
    setPendingFocus(null)
    if (tab === 'json') {
      const area = jsonArea.current
      const span = locatePointer(text, pendingFocus.pointer)
      area?.focus()
      if (area && span) {
        area.setSelectionRange(span.start, span.end)
        const line = text.slice(0, span.start).split('\n').length
        area.scrollTop = Math.max(0, (line - 4) * 18)
      }
      return
    }
    let pointer = pendingFocus.pointer
    for (;;) {
      const target = root.current.querySelector<HTMLElement>('[data-pointer="' + CSS.escape(pointer) + '"]')
      if (target) {
        target.scrollIntoView({ block: 'center' })
        target.focus({ preventScroll: true })
        return
      }
      if (!pointer) return
      pointer = pointer.slice(0, pointer.lastIndexOf('/'))
    }
  }, [pendingFocus, tab, text])

  function focusIssue(issue: ValidationIssue) {
    const segments = pointerSegments(issue.path)
    if (!parsed.ok || issue.code.startsWith('json.')) setTab('json')
    else if (segments[0] === 'scenes' && /^\d+$/.test(segments[1] ?? '')) {
      setSceneIndex(Number(segments[1]))
      setTab('scene')
    } else if (segments[0] === 'data') setTab('data')
    else if (segments[0] === 'brand' || segments[0] === 'destination' || segments[0] === 'audio') setTab('document')
    else setTab('json')
    setPendingFocus({ pointer: issue.path })
  }

  function selectScene(index: number) {
    setSceneIndex(index)
    setTab('scene')
    const scene = composition?.scenes[index]
    if (scene) setFrame(scene.startFrame)
  }

  async function openRevision(revisionId: string) {
    if (dirty && !window.confirm('Descartar as alterações não salvas e abrir outra revisão?')) return
    setOpening(revisionId); setLoadError('')
    try {
      const document = await animationApi.document(projectId, revisionId)
      setLoaded({ revisionId, text: document })
      setText(document)
      setServerCheck(null); setShot(null); setSaveMessage(null)
    } catch (err) {
      setLoadError(errorText(err))
    } finally {
      setOpening('')
    }
  }

  // After an import created (or replayed) a revision: refresh the list and, unless the editor holds unsaved edits,
  // open it. Failures here are shown as a load error: the import itself already succeeded.
  async function importApplied(result: ApplyResult) {
    try {
      await reloadDetail()
      if (!dirty) await openRevision(result.revisionId)
    } catch (err) {
      setLoadError(errorText(err))
    }
  }

  async function makeCurrent(revisionId: string) {
    if (!detail) return
    setSaveMessage(null)
    try {
      await animationApi.setCurrent(projectId, revisionId, detail.project.currentRevisionId)
      await reloadDetail()
    } catch (err) {
      setSaveMessage({ kind: 'error', text: errorText(err), conflict: err instanceof AnimationApiError && err.status === 409 })
    }
  }

  async function save() {
    if (!detail) return
    const sent = text
    setSaving(true); setSaveMessage(null)
    try {
      const saved = await animationApi.saveRevision(projectId, sent, detail.project.currentRevisionId)
      setLoaded({ revisionId: saved.revision.id, text: sent })
      setServerCheck({ text: sent, source: 'save', issues: saved.revision.warnings, valid: true, composition: null })
      setSaveMessage({ kind: 'ok', text: saved.created ? 'Revisão ' + saved.revision.number + ' salva e marcada como atual.' : 'Sem mudança: os bytes são os da revisão atual (' + saved.revision.number + ').' })
      await reloadDetail()
    } catch (err) {
      if (err instanceof AnimationApiError && err.status === 422 && err.issues) {
        setServerCheck({ text: sent, source: 'save', issues: err.issues, valid: false, composition: null })
        setSaveMessage({ kind: 'error', text: 'A API recusou o documento: nada foi gravado. Veja as issues em "Validação e lint".' })
      } else {
        setSaveMessage({ kind: 'error', text: errorText(err), conflict: err instanceof AnimationApiError && err.status === 409 })
      }
    } finally {
      setSaving(false)
    }
  }

  async function checkOnServer() {
    const sent = text
    setChecking(true); setServerError('')
    try {
      // With the project: asset props are checked against its store, as saving does.
      const result = await animationApi.validate(sent, undefined, projectId)
      setServerCheck({ text: sent, source: 'validate', issues: result.issues, valid: result.valid, composition: result.composition })
    } catch (err) {
      setServerError(errorText(err))
    } finally {
      setChecking(false)
    }
  }

  function addScene(value: string) {
    if (!catalog) return
    edit(next => {
      const list = asArr(next.scenes)
      const context = { dataIds: dataIds(next), brandSurfaces: documentBrand?.surfaces }
      if (value === 'layers') {
        const element = catalog.manifest.elements.find(item => item.id === 'basic.solid') ?? catalog.manifest.elements[0]
        if (element) list.push(layersScene(element, uniqueSceneName(next, 'Cena livre'), context))
      } else {
        const template = catalog.manifest.templates.find(item => entryKey(item) === value)
        if (template) list.push(templateScene(template, uniqueSceneName(next, template.name), context))
      }
      next.scenes = list
    })
    setSceneIndex(scenes.length)
    setTab('scene')
  }

  function moveScene(from: number, to: number) {
    edit(next => {
      const list = asArr(next.scenes)
      const [item] = list.splice(from, 1)
      list.splice(to, 0, item)
    })
    setSceneIndex(to)
  }

  function duplicateScene(index: number) {
    edit(next => {
      const list = asArr(next.scenes)
      const copy = structuredClone(asObj(list[index]))
      copy.id = newId()
      copy.name = uniqueSceneName(next, String(copy.name ?? 'Cena') + ' (cópia)')
      if (Array.isArray(copy.layers)) copy.layers = copy.layers.map(layer => ({ ...asObj(layer), id: newId() }))
      list.splice(index + 1, 0, copy)
    })
    setSceneIndex(index + 1)
  }

  function removeScene(index: number) {
    const name = String(asObj(scenes[index]).name ?? 'cena ' + (index + 1))
    if (!window.confirm('Remover a cena "' + name + '"?')) return
    edit(next => { next.scenes = asArr(next.scenes).filter((_, i) => i !== index) })
    setSceneIndex(Math.max(0, index - 1))
  }

  const revisions = detail?.revisions ?? []
  const loadedRevision = revisions.find(item => item.id === loaded?.revisionId) ?? null
  const referenced = useMemo(() => {
    const ids = new Set<string>()
    for (const scene of composition?.scenes ?? []) {
      const visit = (value: unknown) => {
        if (Array.isArray(value)) value.forEach(visit)
        else if (value && typeof value === 'object') Object.entries(value).forEach(([key, item]) => { if (key === 'dataRef' && typeof item === 'string') ids.add(item); else visit(item) })
      }
      visit(scene.kind === 'template' ? scene.props : scene.layers.map(layer => layer.props))
    }
    return ids
  }, [composition])

  const parityBlocked = !loaded?.revisionId ? 'Salve uma revisão para comparar: o backend só renderiza revisões gravadas.'
    : dirty ? 'O editor tem alterações não salvas: o PNG seria da revisão gravada, não do que o Player mostra. Salve antes de comparar.'
      : stale ? 'A prévia mostra a última versão válida, não a revisão aberta.'
        : null

  const blocked = catalogError ? <span role="alert">Sem manifesto: {catalogError}</span>
    : !catalog ? <span role="status">Carregando o manifesto…</span>
      : !composition ? <span>O documento ainda não é válido: corrija os erros para ver a prévia.</span>
        : brandFonts?.error ? <span role="alert">{brandFonts.error} <button type="button" onClick={() => setFontAttempt(n => n + 1)}>Tentar de novo</button></span>
          : !brandFonts?.tokens ? <span role="status">Carregando as fontes da marca…</span>
            : playerAssets.error ? <span>Os assets desta prévia não puderam ser preparados.</span>
              : <span role="status">Preparando os assets da prévia…</span>

  const environmentProblems = environment?.components.filter(item => !item.ok) ?? []

  if (loadError && !detail) return <main className="animation-studio">
    <nav aria-label="Navegação do Studio"><a href="/animation">← Todas as animações</a></nav>
    <p role="alert" className="animation-error">{loadError}</p>
  </main>

  return <main className="animation-studio" ref={root}>
    <nav aria-label="Navegação do Studio"><a href="/animation">← Todas as animações</a></nav>
    <header className="animation-head">
      <div>
        <h1>{detail?.project.name ?? 'Carregando…'}</h1>
        <p className="animation-muted">
          {loaded?.revisionId ? 'Revisão ' + (loadedRevision?.number ?? '?') + (detail?.project.currentRevisionId === loaded.revisionId ? ' (atual)' : ' (não é a atual)') : 'Documento novo, ainda sem revisão'}
          {dirty && ' · alterações não salvas'}
        </p>
      </div>
      <div className="animation-row">
        <button type="button" className="animation-primary" disabled={!dirty || saving || !parsed.ok || !detail} onClick={() => void save()}>
          {saving ? 'Salvando…' : 'Salvar revisão'}
        </button>
        {loaded?.revisionId && dirty && <button type="button" onClick={() => { if (window.confirm('Descartar as alterações não salvas?')) setText(loaded.text) }}>Descartar alterações</button>}
      </div>
    </header>
    {saveMessage && <p role={saveMessage.kind === 'error' ? 'alert' : 'status'} className={saveMessage.kind === 'error' ? 'animation-error' : 'animation-ok'}>
      {saveMessage.text}
      {saveMessage.conflict && <> <button type="button" className="animation-link" onClick={() => void reloadDetail()}>Recarregar o projeto</button></>}
    </p>}
    {loadError && <p role="alert" className="animation-error">{loadError}</p>}
    <div className="animation-status-bar">
      {environmentError ? <span className="animation-error">Ambiente: {environmentError}</span>
        : !environment ? <span role="status" className="animation-muted">Conferindo o ambiente de render…</span>
          : environment.ready ? <span className="animation-ok">Ambiente de render pronto</span>
            : <details className="animation-env"><summary className="animation-error">Ambiente incompleto: {environmentProblems.map(item => item.name).join(', ')} (quadros e renders indisponíveis)</summary>
              <ul>{environmentProblems.map(item => <li key={item.name}><code>{item.code}</code> {item.message}{item.hint && <> · <span className="animation-muted">{item.hint}</span></>}</li>)}</ul>
            </details>}
      {catalog && (catalog.matches
        ? <span className="animation-ok">Studio e API com o mesmo catálogo</span>
        : <span className="animation-error" title={catalog.missing.join(', ')}>O catálogo do Studio difere do manifesto da API: rode npm run build em animation/ e recarregue. A prévia pode divergir do render.{catalog.missing.length ? ' Sem componente: ' + catalog.missing.join(', ') + '.' : ''}</span>)}
    </div>

    <div className="animation-layout">
      <aside className="animation-side">
        <section className="animation-panel" aria-labelledby="animation-revisions-title">
          <h2 id="animation-revisions-title">Revisões</h2>
          {!detail && <p role="status" className="animation-muted">Carregando…</p>}
          {detail && revisions.length === 0 && <p className="animation-muted">Nenhuma revisão ainda. Salve para criar a primeira.</p>}
          <ol className="animation-revisions" reversed>
            {[...revisions].reverse().map(revision => <li key={revision.id} aria-current={revision.id === loaded?.revisionId ? 'true' : undefined}>
              <div>
                <strong>Revisão {revision.number}</strong>
                {revision.id === detail?.project.currentRevisionId && <span className="animation-badge" data-status="completed">atual</span>}
                <span className="animation-muted">{new Date(revision.createdAt).toLocaleString('pt-BR')} · {revision.sceneCount} cenas · {(revision.durationFrames / 30).toFixed(1).replace('.', ',')} s{revision.warnings.length ? ' · ' + revision.warnings.length + ' avisos' : ''}</span>
                <code className="animation-muted" title={revision.documentSha256}>{revision.documentSha256.slice(0, 12)}</code>
              </div>
              <div className="animation-row">
                <button type="button" disabled={revision.id === loaded?.revisionId || opening !== ''} onClick={() => void openRevision(revision.id)}>
                  {opening === revision.id ? 'Abrindo…' : 'Abrir'}
                </button>
                {revision.id !== detail?.project.currentRevisionId && <button type="button" onClick={() => void makeCurrent(revision.id)}>Tornar atual</button>}
              </div>
            </li>)}
          </ol>
          <p className="animation-muted">Revisões são imutáveis; "Tornar atual" só move o ponteiro.</p>
        </section>

        <section className="animation-panel" aria-labelledby="animation-scenes-title">
          <h2 id="animation-scenes-title">Cenas</h2>
          {!doc && <p className="animation-error">JSON inválido: corrija na aba JSON.</p>}
          <ol className="animation-scenes">
            {scenes.map((raw, index) => {
              const scene = asObj(raw)
              const resolved = composition?.scenes.find(item => item.id === scene.id)
              const template = catalog && scene.kind === 'template' ? findEntry(catalog.manifest.templates, scene.template) : undefined
              const sceneErrors = issues.filter(issue => issue.severity === 'error' && issue.path.startsWith('/scenes/' + index + '/')).length
              return <li key={typeof scene.id === 'string' ? scene.id + index : index} aria-current={index === selected ? 'true' : undefined}>
                <button type="button" className="animation-scene-button" onClick={() => selectScene(index)}>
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
          {doc && catalog && <label className="animation-field">
            <span className="animation-field-label">Adicionar cena</span>
            <select value="" onChange={event => { if (event.target.value) addScene(event.target.value) }}>
              <option value="">— template ou camadas —</option>
              {catalog.manifest.templates.map(entry => <option key={entryKey(entry)} value={entryKey(entry)}>{entry.name} ({entryKey(entry)})</option>)}
              <option value="layers">Cena livre com camadas</option>
            </select>
          </label>}
          {composition && <p className="animation-muted">Total: {composition.durationFrames} quadros · {(composition.durationFrames / composition.fps).toFixed(2).replace('.', ',')} s{stale ? ' (última versão válida)' : ''}</p>}
        </section>

        <Checkpoints projectId={projectId} revisionNumber={loadedRevision?.number ?? null} />
      </aside>

      <section className="animation-editor" aria-label="Editor">
        <div className="animation-tabs" role="tablist" aria-label="Partes do documento">
          {(Object.keys(tabLabels) as Tab[]).map(item => <button key={item} type="button" role="tab" aria-selected={tab === item} onClick={() => setTab(item)}>{tabLabels[item]}</button>)}
        </div>
        <div className="animation-tab-body" role="tabpanel" aria-label={tabLabels[tab]}>
          {!loaded && <p role="status" className="animation-muted">{opening ? 'Abrindo a revisão…' : 'Carregando o documento…'}</p>}
          {loaded && tab !== 'json' && tab !== 'exchange' && tab !== 'guide' && !doc && <p className="animation-error">O texto não é JSON válido ({parsed.ok ? '' : parsed.error}). Corrija na aba JSON.</p>}
          {loaded && tab === 'scene' && doc && catalog && (scenes.length
            ? <SceneEditor key={selected} doc={doc} index={selected} manifest={catalog.manifest} context={fieldContext} onEdit={edit} />
            : <p className="animation-muted">Sem cenas. Adicione uma na lista de cenas.</p>)}
          {loaded && tab === 'data' && doc && <DataEditor data={doc.data} context={fieldContext} referenced={referenced}
            onChange={next => edit(target => { if (next === undefined) delete target.data; else target.data = next })} />}
          {loaded && tab === 'document' && doc && catalog && <div className="animation-props">
            <label className="animation-field">
              <span className="animation-field-label">Marca</span>
              <select data-pointer="/brand" value={typeof doc.brand === 'string' ? doc.brand : ''} onChange={event => edit(target => { target.brand = event.target.value })}>
                {!catalog.manifest.brands.some(item => item.id === doc.brand) && <option value={String(doc.brand ?? '')}>{String(doc.brand ?? '(sem marca)')} (fora do manifesto)</option>}
                {catalog.manifest.brands.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
              </select>
              <span className="animation-muted">Cores e fontes vêm da marca; as fontes são os arquivos locais do kit, sem fonte substituta.</span>
            </label>
            {doc.version === 2 && <label className="animation-field">
              <span className="animation-field-label">Destino</span>
              <select data-pointer="/destination" value={typeof doc.destination === 'string' ? doc.destination : ''}
                onChange={event => edit(target => { if (event.target.value === '') delete target.destination; else target.destination = event.target.value })}>
                <option value="">(não informado: vale a régua do post)</option>
                <option value="organic">Post</option>
                <option value="ad">Anúncio</option>
                {typeof doc.destination === 'string' && !(DESTINATIONS as readonly string[]).includes(doc.destination) && <option value={doc.destination}>{doc.destination} (inválido)</option>}
              </select>
              <span className="animation-muted">Não muda o desenho. Em anúncio, o lint avisa texto e legenda que a interface dos anúncios pode cobrir.</span>
            </label>}
            <p className="animation-muted">Formato fixo da v1: {String(doc.width)} × {String(doc.height)}, {String(doc.fps)} fps. O rascunho sai em 720 × 1280 com o mesmo layout.</p>
            <div className="animation-field" data-pointer="/audio" tabIndex={-1}>
              <span className="animation-field-label">Áudio</span>
              {doc.audio === undefined
                ? <p className="animation-muted">Sem narração. Cenas usam duração em quadros. (Narração e legendas chegam na F4; para vincular uma revisão de narração, edite audio.narration na aba JSON.)</p>
                : <pre className="animation-code">{JSON.stringify(doc.audio, null, 2)}</pre>}
            </div>
          </div>}
          {tab === 'exchange' && <ExchangePanel projectId={projectId} project={detail?.project ?? null}
            currentRevision={revisions.find(item => item.id === detail?.project.currentRevisionId) ?? null}
            brands={catalog?.manifest.brands.map(item => ({ id: item.id, name: item.name })) ?? []}
            editorDocument={doc} dirty={dirty} onApplied={importApplied} onOpenRevision={id => void openRevision(id)} />}
          {tab === 'guide' && <BrandGuidePanel brands={catalog?.manifest.brands ?? []} initialBrand={typeof doc?.brand === 'string' ? doc.brand : undefined} />}
          {loaded && tab === 'json' && <div className="animation-json">
            <div className="animation-row">
              <button type="button" disabled={!parsed.ok} onClick={() => { if (parsed.ok) setText(serializeDocument(parsed.doc)) }}>Formatar</button>
              <span className={parsed.ok ? 'animation-muted' : 'animation-error'}>{parsed.ok ? new TextEncoder().encode(text).length + ' bytes · enviado à API como está' : 'JSON inválido: ' + parsed.error}</span>
            </div>
            <textarea ref={jsonArea} value={text} spellCheck={false} aria-label="Documento JSON" onChange={event => setText(event.target.value)} />
          </div>}
        </div>
      </section>

      <section className="animation-preview" aria-label="Prévia">
        <div className={'animation-preview-row' + (shot && parityMode === 'side' ? ' is-split' : '')}>
          <AnimationPlayer composition={composition} environment={environmentForPlayer} blocked={blocked} frame={frame} onFrameChange={setFrame} guides={guides}
            overlay={shot ? <ParityOverlay shot={shot} mode={parityMode} opacity={parityOpacity} /> : undefined}
            note={<>
              {stale && <p className="animation-note">Prévia da última versão válida: o documento atual tem erros.</p>}
              {playerAssets.loading && <p role="status" className="animation-muted">Preparando os assets da prévia (quadros de vídeo extraídos pela API)…</p>}
              {playerAssets.error && <p role="alert" className="animation-error">Assets da prévia: {playerAssets.error} <button type="button" onClick={playerAssets.retry}>Tentar de novo</button></p>}
            </>} />
          {shot && parityMode === 'side' && <figure className="animation-parity-side">
            <ScaledStage label={'PNG do backend, quadro ' + shot.frame}>
              <img src={shot.url} alt={'PNG renderizado pelo backend, quadro ' + shot.frame} width={1080} height={1920} />
            </ScaledStage>
            <figcaption>Backend · quadro {shot.frame}</figcaption>
          </figure>}
        </div>
        <fieldset className="animation-guides-toggle">
          <legend>Guias de área segura (só na prévia)</legend>
          <label><input type="checkbox" checked={guides.minimum} onChange={event => setGuides({ ...guides, minimum: event.target.checked })} /> Mínima: {margins(MINIMUM_MARGINS)}</label>
          <label><input type="checkbox" checked={guides.conservative} onChange={event => setGuides({ ...guides, conservative: event.target.checked })} /> {doc?.destination === 'ad' ? 'Livre no anúncio: x ' + AD_FREE_AREA.left + ' a ' + AD_FREE_AREA.right + ', y ' + AD_FREE_AREA.top + ' a ' + AD_FREE_AREA.bottom : 'Conservadora: ' + margins(CONSERVATIVE_MARGINS)}</label>
        </fieldset>
        <ParityCheck projectId={projectId} revisionId={loaded?.revisionId ?? null} revisionNumber={loadedRevision?.number ?? null} frame={frame}
          blockedReason={parityBlocked} shot={shot} onShot={setShot} mode={parityMode} onMode={setParityMode} opacity={parityOpacity} onOpacity={setParityOpacity}
          onSeek={setFrame} />
        <ValidationPanel localIssues={local?.issues ?? null} drawingIssues={drawingIssues} serverCheck={serverCheck} currentText={text} checking={checking} serverError={serverError}
          onServerCheck={() => void checkOnServer()} onFocus={focusIssue}
          needsServer={!!doc && (doc.audio !== undefined || !!local?.issues.some(issue => /^(audio\.narration\.|audio\.music\.|props\.asset\.)/.test(issue.code)))} />
        {loaded?.revisionId && loadedRevision && <RenderPanel projectId={projectId} revisionId={loaded.revisionId} revisionNumber={loadedRevision.number} dirty={dirty} onFocus={focusIssue} />}
        {!loaded?.revisionId && <section className="animation-panel"><h2>Render</h2><p className="animation-muted">Salve uma revisão para renderizar o rascunho ou a entrega.</p></section>}
      </section>
    </div>
  </main>
}
