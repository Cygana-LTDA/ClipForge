import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { readLocation, replaceLocation, subscribeLocation, workspacePaths } from '../../shared/navigation'
import { useOneStop } from '../../shared/useOneStop'
import { useSpaceKey } from '../../sequence/stage/useSpaceKey'
import ToolButton from '../../sequence/tools/ToolButton'
import ToolExample from '../../sequence/tools/ToolExample'
import { useToolExamples } from '../../sequence/tools/toolExamples'
import ToolSearch from '../../sequence/tools/ToolSearch'
import { adTools } from '../../sequence/tools/tools'
import type { AdToolId } from '../../sequence/tools/tools'
import { useDeskKeys } from '../desk/useDeskKeys'
import '../desk/desk.css'
import './ad.css'
import { adProblem, readVerticalAd, verticalAdVideoUrl } from './adApi'
import type { Said, VerticalAdDetail } from './adApi'
import { isPendingItem, PREROLL_SECONDS } from './adListening'
import { Trouble } from './AdParts'
import AdStage from './AdStage'
import type { AdView } from './AdStage'
import AdTimeline from './AdTimeline'
import { ListeningOptions, ListeningShelf } from './ListeningPanel'
import { MusicOptions, MusicShelf } from './MusicPanel'
import { SheetOptions, SheetShelf, SheetView } from './SheetPanel'
import { SummaryOptions, SummaryShelf } from './SummaryPanel'
import { TakesOptions, TakesShelf } from './TakesPanel'
import { useAdPlayer } from './useAdPlayer'
import { useDecisions, useListening } from './useListening'
import { useMusic } from './useMusic'
import { useSheet } from './useSheet'
import { useVoices } from './useVoices'
import VoiceMap from './VoiceMap'
import { VoicesOptions, VoicesShelf } from './VoicesPanel'

const toolIn = (location: string): AdToolId => {
  const asked = new URL(location).searchParams.get('aba')
  return adTools.find(tool => tool.id === asked)?.id ?? 'escuta'
}

/** A vertical ad in Edição. The ad is made by the agent: here the person listens, decides, picks the music and checks. */
export default function AdDesk({ slug, picker }: { slug: string; picker?: ReactNode }) {
  const [ad, setAd] = useState<VerticalAdDetail>()
  const [reading, setReading] = useState(true)
  const [problem, setProblem] = useState<Said>()
  const [turn, setTurn] = useState(0)
  const [searching, setSearching] = useState(false)
  const examples = useToolExamples()
  const tool = toolIn(useSyncExternalStore(subscribeLocation, readLocation))
  const openTool = useCallback((id: AdToolId) => {
    const address = new URL(readLocation())
    address.searchParams.set('aba', id)
    replaceLocation(address)
  }, [])
  useDeskKeys(id => { if (id === 'search') setSearching(true) }, false)

  useEffect(() => {
    const controller = new AbortController()
    readVerticalAd(slug, controller.signal).then(value => { if (!controller.signal.aborted) { setAd(value); setProblem(undefined) } })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setProblem(adProblem(failure)) })
      .finally(() => { if (!controller.signal.aborted) setReading(false) })
    return () => controller.abort()
  }, [slug, turn])
  // The ad that is open stays on the screen while it is read again, so the video and what is half written go on.
  const readAgain = useCallback(() => { setReading(true); setTurn(value => value + 1) }, [])

  const title = ad?.title
  useEffect(() => {
    if (!title) return
    const before = document.title
    document.title = `${title} · Edição · ClipForge`
    return () => { document.title = before }
  }, [title])

  return <div className="editor-desk" data-examples={examples ? 'on' : 'off'}>
    <header className="desk-header">
      <h1 className="visually-hidden">Edição</h1>
      <a className="desk-back" href={workspacePaths.editing} aria-label="Escolher outro vídeo" title="Escolher outro vídeo">←</a>
      {picker}
      <span className="ad-kind">Anúncio vertical</span>
      <div className="desk-actions">
        <button type="button" className="secondary" disabled={reading} title="Ler de novo o que o agente mudou" onClick={readAgain}>{reading ? 'Lendo…' : 'Atualizar'}</button>
        <ToolButton id="search" onClick={() => setSearching(true)}><kbd>Ctrl K</kbd></ToolButton>
      </div>
      {searching && <ToolSearch among={adTools} hint="Escreva legenda, música, voz…" unavailable={() => ad ? undefined : 'O anúncio ainda não abriu'} onClose={() => setSearching(false)}
        onOpen={found => { setSearching(false); openTool(found.id as AdToolId) }} />}
    </header>
    <div className="desk-notices">{ad && problem && <Trouble said={{ ...problem, text: `Não deu para atualizar. ${problem.text}` }} />}</div>
    {ad ? <OpenAd ad={ad} tool={tool} openTool={openTool} onChanged={readAgain} />
      : <div className="desk ad-closed">{problem ? <Trouble said={problem} onAgain={readAgain} /> : <p role="status">Abrindo o anúncio…</p>}</div>}
  </div>
}

function OpenAd({ ad, tool, openTool, onChanged }: { ad: VerticalAdDetail; tool: AdToolId; openTool: (id: AdToolId) => void; onChanged: () => void }) {
  // Each tool asks for what it shows the first time it opens, and keeps it: going to another and back loses nothing.
  const [opened, setOpened] = useState<readonly AdToolId[]>([tool])
  if (!opened.includes(tool)) setOpened([...opened, tool])
  const [asked, setAsked] = useState<{ tool: AdToolId; view: AdView }>()
  const [take, setTake] = useState('')
  const [mapHidden, setMapHidden] = useState(false)

  const decisions = useDecisions(ad)
  const music = useMusic(ad, opened.includes('trilha'))
  const voices = useVoices(ad.slug, opened.includes('vozes'))
  const version = tool === 'trilha' ? music.playing : undefined
  const source = version ? verticalAdVideoUrl(ad.slug, version) : ad.output.exists ? verticalAdVideoUrl(ad.slug) : null
  const [start] = useState(() => {
    const first = tool === 'escuta' ? decisions.items.find(isPendingItem) ?? decisions.items[0] : undefined
    return first ? Math.max(0, first.start - PREROLL_SECONDS) : 0
  })
  const player = useAdPlayer(source, start)
  const listening = useListening({ ad, ...decisions, player, open: tool === 'escuta', onDecided: onChanged })

  const hasSheet = ad.hasPreview !== false
  const usual: AdView = tool === 'previa' || (!source && hasSheet) ? 'sheet' : 'video'
  const view = asked?.tool === tool ? asked.view : usual
  const sheet = useSheet(ad.slug, view === 'sheet' || opened.includes('previa'))
  const show = (next: AdView) => { if (next === 'sheet') player.pause(); setAsked({ tool, view: next }) }
  useSpaceKey(view === 'video' && source !== null, tool === 'escuta' && listening.selected ? listening.toggle : player.playing ? player.pause : () => void player.play())

  // Whoever leaves for the sheet does not go on hearing the video.
  const { pause } = player
  useEffect(() => { if (view === 'sheet') pause() }, [view, pause])

  const opening = {
    point: (item: typeof decisions.items[number]) => { openTool('escuta'); setAsked({ tool: 'escuta', view: 'video' }); listening.choose(item) },
    take: (id: string) => { openTool('trechos'); setTake(id) },
    music: () => openTool('trilha'),
  }
  const about = adTools.find(entry => entry.id === tool)!
  const map = tool === 'vozes' ? voices.map : undefined
  const { stop, list } = useOneStop(adTools.length, adTools.findIndex(entry => entry.id === tool), 'ArrowUp', 'ArrowDown')
  const { shelf, options } = {
    escuta: { shelf: <ListeningShelf ad={ad} listening={listening} />, options: <ListeningOptions listening={listening} player={player} /> },
    vozes: { shelf: <VoicesShelf ad={ad} voices={voices} />, options: <VoicesOptions voices={voices} /> },
    trechos: { shelf: <TakesShelf ad={ad} chosen={take} onChoose={next => { setTake(next.id); if (next.out != null) player.goTo(next.out) }} />, options: <TakesOptions ad={ad} chosen={take} /> },
    trilha: { shelf: <MusicShelf music={music} />, options: <MusicOptions ad={ad} music={music} /> },
    previa: { shelf: <SheetShelf />, options: <SheetOptions ad={ad} sheet={sheet} /> },
    resumo: { shelf: <SummaryShelf ad={ad} />, options: <SummaryOptions ad={ad} /> },
  }[tool]

  return <div className="desk" data-area="ad">
    <nav className="desk-rail" aria-label="Ferramentas" {...list}>
      {adTools.map((entry, index) => <ToolButton key={entry.id} id={entry.id} beside stop={index === stop} pressed={entry.id === tool} onClick={() => openTool(entry.id)}>
        {entry.id === 'escuta' && listening.waiting > 0 && <span className="ad-count" aria-label={`${listening.waiting} a decidir`}>{listening.waiting}</span>}
      </ToolButton>)}
    </nav>
    <section className="desk-shelf" tabIndex={-1} aria-label={about.name}>
      <header className="ad-about"><div><h2>{about.name}</h2><p>{about.phrase}</p></div><div className="tool-choice"><ToolExample id={tool} /></div></header>
      {shelf}
    </section>
    <AdStage ad={ad} source={source} player={player} view={view} onView={hasSheet || tool === 'previa' ? show : undefined} sheet={<SheetView ad={ad} sheet={sheet} />}
      version={version && (version.outputName ?? version.id)} onBack={() => music.hear('')} />
    <aside className="desk-options" aria-label={`Opções: ${about.name}`}>{options}</aside>
    <section className="desk-timeline" tabIndex={-1} aria-label="Linha do tempo">
      {map && !mapHidden ? <VoiceMap ad={ad} map={map} onBack={() => setMapHidden(true)} />
        : <AdTimeline ad={ad} items={decisions.items} player={player} chosen={{ point: tool === 'escuta' ? listening.selected?.id : undefined, take: tool === 'trechos' ? take : undefined }}
          opening={opening} onVoices={map ? () => setMapHidden(false) : undefined} />}
    </section>
  </div>
}
