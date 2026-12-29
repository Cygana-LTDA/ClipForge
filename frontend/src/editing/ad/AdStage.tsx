import type { CSSProperties, ReactNode } from 'react'
import { framesOf } from '../../sequence/base/sequenceTime'
import { StageBar } from '../../sequence/stage/StageBar'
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
  return <section className="desk-stage" aria-label="Vídeo do anúncio">
    {onView && <div className="stage-views" role="group" aria-label="O que o palco mostra">
      <button type="button" aria-pressed={view === 'video'} onClick={() => onView('video')}>Vídeo</button>
      <button type="button" aria-pressed={view === 'sheet'} onClick={() => onView('sheet')}>Quadros</button>
    </div>}
    {view === 'sheet' && <><div className="stage-dock ad-dock">{sheet}</div>
      {!source && <div className="stage-bar">O vídeo deste anúncio ainda não está pronto. Estes são os quadros do plano dele.</div>}</>}
    <div className="stage-edited" hidden={view !== 'video'}>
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
      </Bar>}
    </div>
  </section>
}

function Bar({ ad, player, children }: { ad: VerticalAdDetail; player: AdPlayer; children: ReactNode }) {
  const seconds = useClock(player)
  return <StageBar playing={player.playing} frame={framesOf(seconds)} total={framesOf(player.length || (ad.timeline?.total ?? 0))} disabled={player.state !== 'ready'}
    onToggle={player.playing ? player.pause : () => void player.play()}>{children}</StageBar>
}
