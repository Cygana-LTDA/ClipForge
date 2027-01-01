/** The narration of a production, with a server of make-believe that answers `window.narration` (tests/narrationPanel.test.ts). */
import { createRoot } from 'react-dom/client'
import ProductionNarrationPanel from '../../src/audio/narration/ProductionNarrationPanel'

declare global { interface Window { ready?: boolean; narration: { jobs: { id: string; status: string }[]; canGenerate: boolean } } }
const job = { progress: 40, errorMessage: null, createdAt: '2027-01-01T12:00:00Z', completedAt: null, scriptRevisionId: 'r', profileId: 'v', resultRevisionId: null }
window.narration = { jobs: [{ id: 'a', status: 'running' }], canGenerate: false }
window.fetch = async url => String(url).includes('/narration-models') ? Response.json([]) : Response.json({
  productionProjectId: 'p', scriptRevisionId: 'r', currentRevisionId: null, currentRevision: null, revisions: [], blockers: [], audit: [],
  profiles: [{ id: 'v', number: 1, createdAt: job.createdAt, document: { modelId: 'm', voice: 'voz', language: 'pt-br', speed: 1 } }],
  jobs: window.narration.jobs.map(one => ({ ...job, ...one })),
  capabilities: { canCreateProfile: true, canGenerate: window.narration.canGenerate, canReviewSegments: false, canReview: false, canReject: false },
})
createRoot(document.getElementById('root')!).render(<ProductionNarrationPanel projectId="p" />)
window.ready = true
