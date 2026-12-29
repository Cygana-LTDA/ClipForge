import { useState } from 'react'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { spanText } from '../base/sequenceTime'
import { currentFade, fadeNames } from './sequenceFade'

/** The exact or the fast transparency, for the project or for one segment. The program explains and does not choose. */
export default function SequenceFadeFields({ document }: { document: SequenceDocument }) {
  const [segmentId, setSegmentId] = useState('')
  const project = currentFade(document, '')
  const followed = fadeNames[project === 'fast' ? 'fast' : 'exact']
  return <>
    <p>Vale quando uma imagem aparece, some ou se mistura com outra. A <strong>exata</strong> calcula ponto por ponto e demora mais para
      exportar. A <strong>rápida</strong> usa um valor só para a imagem inteira: nos testes, 10 s de vídeo com
      transparência o tempo todo caíram de 91 s para 10 s de exportação. A cor sai igual ou com 1 ponto de diferença em 255, que não se vê.</p>
    <label>Onde vale<select name="fadeSegment" value={segmentId} onChange={event => setSegmentId(event.target.value)}>
      <option value="">No vídeo inteiro</option>
      {document.segments.map((segment, index) => <option key={segment.id} value={segment.id}>{index + 1} · {spanText(segment.startFrame, segment.endFrame)} · {segment.label}</option>)}
    </select></label>
    <label>Transparência<select name="fadeChoice" key={segmentId} defaultValue={currentFade(document, segmentId)}>
      <option value="none">{segmentId ? `A do vídeo inteiro (${followed})` : 'Sem escolha (exata, como sempre foi)'}</option>
      <option value="exact">Exata</option>
      <option value="fast">Rápida</option>
    </select></label>
    {!segmentId && <p>Um trecho com escolha própria não segue a do vídeo.</p>}
  </>
}
