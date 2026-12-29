import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode, RefObject } from 'react'
import { framesOf } from '../../sequence/base/sequenceTime'
import { StageBar } from '../../sequence/stage/StageBar'
import ToolIcon from '../../sequence/tools/ToolIcon'
import type { VerticalAdDetail } from './adApi'
import { useClock } from './useAdPlayer'
import type { AdPlayer } from './useAdPlayer'

export type AdView = 'video' | 'sheet'

/** The video of the ad, or the sheet of its frames. The video goes on in the page behind the sheet, so it does not load again. */
export default function AdStage({ ad, source, player, view, onView, sheet, version, onBack }: {
  ad: VerticalAdDetail; source: string | null; player: AdPlayer; view: AdView; onView?: (view: AdView) => void; sheet: ReactNode
  /** The version with music that is playing in the place of the ad. */
  version?: string; onBack: () => void
}) {
  const whole = useRef<HTMLDivElement>(null)
  return <section className="desk-stage" tabIndex={-1} aria-label="Vídeo do anúncio">
    {onView && <div className="stage-views" role="group" aria-label="O que o palco mostra">
      <button type="button" aria-pressed={view === 'video'} onClick={() => onView('video')}>Vídeo</button>
      <button type="button" aria-pressed={view === 'sheet'} onClick={() => onView('sheet')}>Quadros</button>
    </div>}
    {view === 'sheet' && <><div className="stage-dock ad-dock">{sheet}</div>
      {!source && <div className="stage-bar">O vídeo deste anúncio ainda não está pronto. Estes são os quadros do plano dele.</div>}</>}
    <div ref={whole} className="stage-edited" hidden={view !== 'video'}>
      <div className="stage-screen" style={{ '--shape': 9 / 16 } as CSSProperties}>
        {!source ? <p>Este anúncio ainda não tem vídeo pronto. Peça ao agente: «monte o vídeo deste anúncio».</p> : <>
          <video src={source} playsInline preload="auto" aria-label={version ? `Versão com música: ${version}` : `Vídeo do anúncio ${ad.title}`}
            hidden={player.state === 'error'} onClick={player.playing ? player.pause : () => void player.play()} {...player.props} />
          {player.state === 'loading' && <p role="status" className="ad-over">Abrindo o vídeo…</p>}
          {player.state === 'error' && <div className="ad-trouble"><p role="alert">O vídeo não abriu.</p><button type="button" className="secondary" onClick={player.again}>Tentar de novo</button></div>}
        </>}
      </div>
      {source && <Bar ad={ad} player={player}>
        {version && <span className="ad-version-now"><span>Tocando a versão «{version}»</span><button type="button" className="mini-button" onClick={onBack}>Voltar ao vídeo do anúncio</button></span>}
        {player.refused && <span role="alert">O navegador não deixou tocar. Clique em «Tocar».</span>}
        <span className="ad-screen-tools">
          <label><ToolIcon name={player.volume ? 'sound' : 'silent'} />Volume<input type="range" min={0} max={1} step={.05} value={player.volume} onChange={event => player.setLoud(Number(event.target.value))} /></label>
          <FullScreen of={whole} />
        </span>
      </Bar>}
    </div>
  </section>
}

/** The bar goes with the video, so playing, the time and the volume are there too. */
function FullScreen({ of }: { of: RefObject<HTMLElement | null> }) {
  const [on, setOn] = useState(false)
  useEffect(() => {
    const look = () => setOn(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange', look)
    return () => document.removeEventListener('fullscreenchange', look)
  }, [])
  const change = () => { void (on ? document.exitFullscreen() : of.current?.requestFullscreen())?.catch(() => { /* The browser refused, and the video goes on where it is. */ }) }
  // It keeps the focus after it is pressed, and there the space bar has to play.
  return <button type="button" className="mini-button" data-space="plays" aria-pressed={on} onClick={change}><ToolIcon name="fullScreen" />Tela cheia</button>
}

function Bar({ ad, player, children }: { ad: VerticalAdDetail; player: AdPlayer; children: ReactNode }) {
  const seconds = useClock(player)
  return <StageBar playing={player.playing} frame={framesOf(seconds)} total={framesOf(player.length || (ad.timeline?.total ?? 0))} disabled={player.state !== 'ready'}
    onToggle={player.playing ? player.pause : () => void player.play()}>{children}</StageBar>
}
