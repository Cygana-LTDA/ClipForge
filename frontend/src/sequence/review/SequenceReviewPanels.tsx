import type { StagePause } from '../../audio/sequence/SequenceAudioFinishing'
import type { RevisionInfo, SequenceRevision } from '../base/sequenceAssembly'
import type { StageCaptionLayout } from '../captions/SequenceCaptionReport'
import { Docked } from '../desk/DeskPanel'
import { useDesk } from '../desk/sequenceDesk'
import type { StageReframe } from '../framing/SequenceReframeReport'
import SequenceReview from './SequenceReview'
import SequenceReviewContext from './SequenceReviewContext'

/** Everything of «Revisar» about one version. What a report proposes goes to the changes that wait, when the version can be changed. */
export default function SequenceReviewPanels({ path, revision, history, ...stages }: {
  path: string; revision: SequenceRevision; history: RevisionInfo[]
  stageCaptionLayout?: StageCaptionLayout; stageReframe?: StageReframe; stagePause?: StagePause
}) {
  const { check } = useDesk()
  return <>
    <SequenceReview path={path + '/reviews'} revision={revision} history={history} {...stages} />
    <Docked to="review" when={check === 'context'}><div id="sequence-review-context" tabIndex={-1} hidden={check !== 'context'}>
      <SequenceReviewContext path={path} revision={revision} history={history} />
    </div></Docked>
  </>
}
