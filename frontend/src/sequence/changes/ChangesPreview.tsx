import { useEffect } from 'react'
import SequenceCaptionPreview from '../captions/SequenceCaptionPreview'
import { useDesk } from '../desk/sequenceDesk'
import SequenceZoomPreview from '../framing/SequenceZoomPreview'
import { SequenceBrollPreview } from '../overlays/SequenceBrollEditor'
import { SequenceGraphicsPreview } from '../overlays/SequenceGraphicsEditor'
import { hasPictures, placedBy } from './changePictures'
import { bodyOf } from './useChanges'
import type { Changes } from './useChanges'

/** Pictures of the changes that wait, made with the same render as the final video. */
export default function ChangesPreview({ path, changes: { preview, hintedFrames } }: { path: string; changes: Changes }) {
  const { showChanges } = useDesk()
  const any = Boolean(preview && hasPictures(preview.result, preview.asked.operations))
  // The stage goes back to the original when there is no change with pictures any more.
  useEffect(() => { if (!any) showChanges(false) }, [any, showChanges])
  if (!preview || !any) return null
  const { result, asked } = preview
  const { operations } = asked
  const body = bodyOf(asked)
  const { broll, graphics } = placedBy(result, operations)
  return <section className="changes-preview" aria-label="Como as mudanças ficam">
    <header><h3>Como as mudanças ficam</h3><button type="button" className="secondary" onClick={() => showChanges(false)}>Voltar ao vídeo</button></header>
    {result.zoomPreviews && <SequenceZoomPreview key={body} path={path} body={body} previews={result.zoomPreviews} />}
    {result.captionPreviews && <SequenceCaptionPreview key={body} path={path} body={body}
      previews={result.captionPreviews.map(sample => {
        const operation = operations[sample.operationIndex]
        return { ...sample, hintedFrame: operation?.op === 'layout-caption' ? hintedFrames.get(operation) : undefined }
      })} />}
    {broll.length > 0 && <SequenceBrollPreview key={body} path={path} body={body} items={broll} duration={result.document.durationFrames} />}
    {graphics.length > 0 && <SequenceGraphicsPreview key={`graphics-${body}`} path={path} body={body} items={graphics} duration={result.document.durationFrames} />}
  </section>
}
