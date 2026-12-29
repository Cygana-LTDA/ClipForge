import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import {
  AD_FREE_AREA, CONSERVATIVE_MARGINS, DESTINATIONS, MAX_SCENES, MINIMUM_MARGINS, RUNTIME_CONTRACT_VERSION, brands, buildManifest, components, elementEntries, serializeManifest, templateEntries, validateDocument,
} from '@clipforge/animation'
import type { AnimationManifest, RenderEnvironment, ResolvedComposition, ValidationContext, ValidationIssue } from '@clipforge/animation'
import { frameFormatForSize } from '../shared/frameFormats'
import type { FrameArea } from '../shared/frameFormats'
import AnimationPlayer, { ScaledStage } from './AnimationPlayer'
import BrandGuidePanel from './BrandGuidePanel'
import type { Guides } from './AnimationPlayer'
import { AnimationApiError, animationApi, errorText, isAbort } from './animationApi'
import type { EnvironmentReport, ProjectDetail } from './animationApi'
import type { ApplyResult } from './animationExchange'
import { compositionIssues } from './compositionIssues'
import { loadBrandFonts } from './brandFonts'
import type { FontTokens } from './brandFonts'
import CaptionWords from './CaptionWords'
import Checkpoints from './Checkpoints'
import DataEditor from './DataEditor'
import { draftSize, formatChange, formatLabel, formatOfText, limitLabel, manifestForFormat, sizeLabel } from './documentFormat'
import { gestureOf, record, redo, seal, startHistory, undo } from './documentHistory'
import { isTyped } from '../shared/isTyped'
import ExchangePanel from './ExchangePanel'
import {
  asArr, asObj, clock, dataIds, entryKey, layersScene, locatePointer, parseDocument, pointerSegments, serializeDocument,
  starterDocument, templateScene, uniqueSceneName,
} from './documentModel'
import type { Obj } from './documentModel'
import { EntryOptions, UnavailableNote } from './EntryOptions'
import ParityCheck, { ParityOverlay } from './ParityCheck'
import { awaitsAssets, referencedData } from './playerAssets'
import { usePlayerAssets, useProjectAssets } from './projectAssets'
import type { ParityMode, ParityShot } from './ParityCheck'
import type { StageView } from './layerClock'
import type { FieldContext } from './PropsForm'
import RenderPanel from './RenderPanel'
import SceneEditor from './SceneEditor'
import SceneList from './SceneList'
import ValidationPanel from './ValidationPanel'
import type { ServerCheck } from './ValidationPanel'

/** Text of a safe area, from the numbers the lint judges with. */
const margins = (area: typeof MINIMUM_MARGINS) => 'topo ' + area.top + ', base ' + area.bottom + ', esquerda ' + area.left + ', direita ' + area.right

const edges = (area: FrameArea) => 'x ' + area.left + ' a ' + area.right + ', y ' + area.top + ' a ' + area.bottom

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

const noEntries: AnimationManifest['templates'] = []
/** Codes of what only the API knows: narrations, transcripts, tracks and the files of the project. */
const SERVER_ONLY = /^(audio\.narration\.|audio\.music\.|props\.asset\.)/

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
  const [history, setHistory] = useState(() => startHistory(''))
  const text = history.present
  /** A change made by the person: one more step to undo. */
  const setText = useCallback((next: string | ((current: string) => string)) => {
    const gesture = gestureOf(document.activeElement)
    setHistory(current => record(current, typeof next === 'string' ? next : next(current.present), gesture))
  }, [])
  const undoStep = useCallback(() => setHistory(undo), [])
  const redoStep = useCallback(() => setHistory(redo), [])
  /** Another document in the editor: there is nothing of it to undo. */
  const openText = useCallback((next: string) => setHistory(startHistory(next)), [])
  const [sceneIndex, setSceneIndex] = useState(0)
  const [tab, setTab] = useState<Tab>('scene')
  const [frame, setFrame] = useState(0)
  // What a field draws over the picture (layerClock.ts, StageSheet).
  const [over, setOver] = useState<HTMLElement | null>(null)
  const [below, setBelow] = useState<HTMLElement | null>(null)
  const [editing, setEditing] = useState<string | null>(null)
  const [view, setView] = useState<StageView | null>(null)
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
        openText(starterDocument(first.manifest))
        return
      }
      try {
        const document = await animationApi.document(projectId, current, signal)
        setLoaded({ revisionId: current, text: document })
        openText(document)
      } catch (err) {
        if (!isAbort(err)) setLoadError(errorText(err))
      }
    }, () => { /* each failure is already shown by its own handler above */ })
    return () => controller.abort()
  }, [projectId, openText])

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
  const scenes = useMemo(() => asArr(doc?.scenes), [doc])
  // The format is the one the project opened with, not the one being typed: it does not change after creation.
  const format = useMemo(() => formatOfText(loaded?.text ?? ''), [loaded])
  const otherFormat = formatChange(doc, format)
  const manifest = useMemo(() => catalog && manifestForFormat(catalog.manifest, format), [catalog, format])
  // The composition on screen may still be of a document in the other size: it is drawn in its own.
  const stage = (composition && frameFormatForSize(composition.width, composition.height)) ?? format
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
    issuesUnder: pointer => {
      const seen = new Set<string>()
      return issues.filter(({ path, code }) => path.startsWith(pointer + '/') && !seen.has(code + path) && seen.add(code + path))
    },
    undo: { can: history.past.length > 0, run: undoStep },
  }), [history.past.length, undoStep, documentBrand, doc, issues, assetList, assetError, importFile])

  const edit = useCallback((change: (doc: Obj) => void) => setText(current => {
    const next = parseDocument(current)
    if (!next.ok) return current
    change(next.doc)
    return serializeDocument(next.doc)
  }), [setText])

  useEffect(() => {
    const press = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || isTyped(document.activeElement)) return
      const key = event.key.toLowerCase()
      if (key !== 'z' && key !== 'y') return
      event.preventDefault()
      if (key === 'y' || event.shiftKey) redoStep()
      else undoStep()
    }
    window.addEventListener('keydown', press)
    return () => window.removeEventListener('keydown', press)
  }, [undoStep, redoStep])
  /** A drag, a held key and a field left behind each end their step. */
  const endGesture = (event: { target: EventTarget }) => {
    if ((event.target as Element).closest?.('[data-gesture]')) setHistory(seal)
  }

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

  const selectScene = useCallback((index: number) => {
    setSceneIndex(index)
    setTab('scene')
    const scene = composition?.scenes[index]
    if (scene) setFrame(scene.startFrame)
  }, [composition])

  /** From a value that moves: where the picture is below the editor, as on a phone, the page goes to it. */
  function showFrame(next: number) {
    setFrame(next)
    const stage = root.current?.querySelector('.animation-stage-box')?.getBoundingClientRect()
    // In sight already, the page stays still: a drag is asking for this frame.
    if (stage && (stage.top < 0 || stage.bottom > window.innerHeight)) root.current?.querySelector('.animation-player')?.scrollIntoView({ block: 'nearest' })
  }

  /** From the Player: the scene on screen opens in the editor, and the frame stays. */
  function editSceneOnScreen(id: string) {
    const index = scenes.findIndex(scene => asObj(scene).id === id)
    if (index < 0) return
    setSceneIndex(index)
    setTab('scene')
  }

  async function openRevision(revisionId: string) {
    if (dirty && !window.confirm('Descartar as alterações não salvas e abrir outra revisão?')) return
    setOpening(revisionId); setLoadError('')
    try {
      const document = await animationApi.document(projectId, revisionId)
      setLoaded({ revisionId, text: document })
      openText(document)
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
    if (!detail || otherFormat) return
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
    if (!manifest) return
    edit(next => {
      const list = asArr(next.scenes)
      const context = { dataIds: dataIds(next), brandSurfaces: documentBrand?.surfaces }
      if (value === 'layers') {
        const element = manifest.elements.find(item => item.id === 'basic.solid') ?? manifest.elements[0]
        if (element) list.push(layersScene(element, uniqueSceneName(next, 'Cena livre'), context))
      } else {
        const template = manifest.templates.find(item => entryKey(item) === value)
        if (template) list.push(templateScene(template, uniqueSceneName(next, template.name), context))
      }
      next.scenes = list
    })
    setSceneIndex(scenes.length)
    setTab('scene')
  }

  const revisions = detail?.revisions ?? []
  const loadedRevision = revisions.find(item => item.id === loaded?.revisionId) ?? null
  const referenced = useMemo(() => referencedData(composition), [composition])

  const parityBlocked = !loaded?.revisionId ? 'Salve uma revisão para comparar: o backend só renderiza revisões gravadas.'
    : dirty ? 'O editor tem alterações não salvas: o PNG seria da revisão gravada, não do que o Player mostra. Salve antes de comparar.'
      : stale ? 'A prévia mostra a última versão válida, não a revisão aberta.'
        : null

  // The local validator does not see what only the API has: with nothing else wrong, and until the API answers for this text, there
  // is nothing for the person to correct.
  const onlyServer = serverCheck?.text !== text && !!local?.issues.length && local.issues.every(issue => issue.severity !== 'error' || SERVER_ONLY.test(issue.code))

  const blocked = catalogError ? <span role="alert">Sem manifesto: {catalogError}</span>
    : !catalog ? <span role="status">Carregando o manifesto…</span>
      : !composition && onlyServer ? <span>Use «Validar na API» para ver a prévia: a narração, as trilhas e os assets só existem lá.</span>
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

  return <main className="animation-studio" ref={root} onBlur={() => setHistory(seal)} onPointerUp={endGesture} onPointerCancel={endGesture} onKeyUp={endGesture}>
    <nav aria-label="Navegação do Studio"><a href="/animation">← Todas as animações</a></nav>
    <header className="animation-head">
      <div>
        <h1>{detail?.project.name ?? 'Carregando…'}</h1>
        <p className="animation-muted">
          {loaded?.revisionId ? 'Revisão ' + (loadedRevision?.number ?? '?') + (detail?.project.currentRevisionId === loaded.revisionId ? ' (atual)' : ' (não é a atual)') : 'Documento novo, ainda sem revisão'}
          {loaded && ' · ' + formatLabel(format)}
          {dirty && ' · alterações não salvas'}
        </p>
      </div>
      <div className="animation-row">
        <button type="button" disabled={history.past.length === 0} title="Ctrl+Z" onClick={undoStep}>Desfazer</button>
        <button type="button" disabled={history.future.length === 0} title="Ctrl+Y" onClick={redoStep}>Refazer</button>
        <button type="button" className="animation-primary" disabled={!dirty || saving || !parsed.ok || !detail || !!otherFormat} onClick={() => void save()}>
          {saving ? 'Salvando…' : 'Salvar revisão'}
        </button>
        {loaded?.revisionId && dirty && <button type="button" onClick={() => { if (window.confirm('Descartar as alterações não salvas?')) setText(loaded.text) }}>Descartar alterações</button>}
      </div>
    </header>
    {saveMessage && <p role={saveMessage.kind === 'error' ? 'alert' : 'status'} className={saveMessage.kind === 'error' ? 'animation-error' : 'animation-ok'}>
      {saveMessage.text}
      {saveMessage.conflict && <> <button type="button" className="animation-link" onClick={() => void reloadDetail()}>Recarregar o projeto</button></>}
    </p>}
    {otherFormat && <p role="alert" className="animation-error">
      {otherFormat} <button type="button" onClick={() => edit(target => { target.width = format.width; target.height = format.height })}>Voltar para {formatLabel(format)}</button>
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

    <div className="animation-layout" data-format={format.name}>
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
          <SceneList scenes={scenes} selected={selected} composition={composition} issues={issues} templates={manifest?.templates ?? noEntries} onSelect={selectScene} onSelected={setSceneIndex} onEdit={edit} />
          {doc && manifest && <label className="animation-field">
            <span className="animation-field-label">Adicionar cena</span>
            <select value="" disabled={scenes.length >= MAX_SCENES[format.name]} onChange={event => { if (event.target.value) addScene(event.target.value) }}>
              <option value="">— template ou camadas —</option>
              <option value="layers">Cena livre com camadas</option>
              <EntryOptions entries={manifest.templates} format={format} />
            </select>
            <UnavailableNote entries={manifest.templates} format={format} one="modelo" many="modelos" />
          </label>}
          {composition && <p className="animation-muted">Total: {composition.durationFrames} quadros · {(composition.durationFrames / composition.fps).toFixed(2).replace('.', ',')} s{composition.durationFrames >= 60 * composition.fps ? ' (' + clock(composition.durationFrames, composition.fps, true) + ')' : ''}{stale ? ' (última versão válida)' : ''}</p>}
          <p className="animation-muted">Limite na {format.name === 'horizontal' ? 'tela deitada' : 'tela em pé'}: {limitLabel(format)} e {MAX_SCENES[format.name]} cenas.</p>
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
          {loaded && tab === 'scene' && doc && manifest && (scenes.length
            ? <SceneEditor key={selected} doc={doc} index={selected} manifest={manifest} format={format} context={fieldContext} onEdit={edit}
              preview={{ composition, frame, onSeek: showFrame, sheet: { size: stage, over, below, editing, onEditing: setEditing, onView: setView } }} />
            : <p className="animation-muted">Sem cenas. Adicione uma na lista de cenas.</p>)}
          {loaded && tab === 'data' && doc && <DataEditor data={doc.data} pagesOnly={doc.version === 1} context={fieldContext} referenced={referenced}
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
                <option value="ad" disabled={format.name !== 'vertical'}>Anúncio{format.name === 'vertical' ? '' : ' (indisponível na tela deitada)'}</option>
                {typeof doc.destination === 'string' && !(DESTINATIONS as readonly string[]).includes(doc.destination) && <option value={doc.destination}>{doc.destination} (inválido)</option>}
              </select>
              <span className="animation-muted">{format.name === 'vertical'
                ? 'Não muda o desenho. Em anúncio, o lint avisa texto e legenda que a interface dos anúncios pode cobrir.'
                : 'Não muda o desenho. A área livre de anúncio só foi medida com o celular em pé.'}</span>
            </label>}
            <p className="animation-muted">Formato: {formatLabel(format)}, {String(doc.fps)} fps, fixo desde a criação; para trocar, crie outra animação. O rascunho sai em {sizeLabel(draftSize(format))} com o mesmo layout.</p>
            <div className="animation-field" data-pointer="/audio" tabIndex={-1}>
              <span className="animation-field-label">Áudio</span>
              {doc.audio === undefined
                ? <p className="animation-muted">Sem narração. Cenas usam duração em quadros. (Narração e legendas chegam na F4; para vincular uma revisão de narração, edite audio.narration na aba JSON.)</p>
                : <pre className="animation-code">{JSON.stringify(doc.audio, null, 2)}</pre>}
            </div>
            {doc.version === 2 && asObj(doc.audio).narration !== undefined && <CaptionWords doc={doc} words={composition?.words} frame={frame} onEdit={edit} onSeek={showFrame} />}
          </div>}
          {tab === 'exchange' && <ExchangePanel key={format.name} projectId={projectId} format={format} project={detail?.project ?? null}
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
          <AnimationPlayer format={stage} composition={composition} environment={environmentForPlayer} blocked={blocked} frame={frame} onFrameChange={setFrame} onEditScene={editSceneOnScreen} guides={guides} view={view} onSheet={setOver} onBelow={setBelow}
            overlay={shot ? <ParityOverlay shot={shot} mode={parityMode} opacity={parityOpacity} /> : undefined}
            note={<>
              {stale && <p className="animation-note">Prévia da última versão válida: o documento atual tem erros.</p>}
              {playerAssets.loading && <p role="status" className="animation-muted">Preparando os assets da prévia (quadros de vídeo extraídos pela API)…</p>}
              {playerAssets.error && <p role="alert" className="animation-error">Assets da prévia: {playerAssets.error} <button type="button" onClick={playerAssets.retry}>Tentar de novo</button></p>}
            </>} />
          {shot && parityMode === 'side' && <figure className="animation-parity-side">
            <ScaledStage label={'PNG do backend, quadro ' + shot.frame} size={format}>
              <img src={shot.url} alt={'PNG renderizado pelo backend, quadro ' + shot.frame} width={format.width} height={format.height} />
            </ScaledStage>
            <figcaption>Backend · quadro {shot.frame}</figcaption>
          </figure>}
        </div>
        <fieldset className="animation-guides-toggle">
          <legend>Guias de área segura (só na prévia)</legend>
          <label><input type="checkbox" checked={guides.minimum} onChange={event => setGuides({ ...guides, minimum: event.target.checked })} /> {stage.textArea ? 'Área de texto: ' + edges(stage.textArea) : 'Mínima: ' + margins(MINIMUM_MARGINS)}</label>
          <label><input type="checkbox" checked={guides.conservative} onChange={event => setGuides({ ...guides, conservative: event.target.checked })} /> {stage.captionArea ? 'Faixa da legenda: ' + edges(stage.captionArea) : doc?.destination === 'ad' ? 'Livre no anúncio: x ' + AD_FREE_AREA.left + ' a ' + AD_FREE_AREA.right + ', y ' + AD_FREE_AREA.top + ' a ' + AD_FREE_AREA.bottom : 'Conservadora: ' + margins(CONSERVATIVE_MARGINS)}</label>
        </fieldset>
        <ParityCheck format={format} projectId={projectId} revisionId={loaded?.revisionId ?? null} revisionNumber={loadedRevision?.number ?? null} frame={frame}
          blockedReason={parityBlocked} shot={shot} onShot={setShot} mode={parityMode} onMode={setParityMode} opacity={parityOpacity} onOpacity={setParityOpacity}
          onSeek={setFrame} />
        <ValidationPanel localIssues={local?.issues ?? null} drawingIssues={drawingIssues} serverCheck={serverCheck} currentText={text} checking={checking} serverError={serverError}
          onServerCheck={() => void checkOnServer()} onFocus={focusIssue}
          needsServer={!!doc && (doc.audio !== undefined || !!local?.issues.some(issue => SERVER_ONLY.test(issue.code)))} />
        {loaded?.revisionId && loadedRevision && <RenderPanel format={format} projectId={projectId} revisionId={loaded.revisionId} revisionNumber={loadedRevision.number} dirty={dirty} onFocus={focusIssue} />}
        {!loaded?.revisionId && <section className="animation-panel"><h2>Render</h2><p className="animation-muted">Salve uma revisão para renderizar o rascunho ou a entrega.</p></section>}
      </section>
    </div>
  </main>
}
