import { skillPaths } from './adApi'
import type { VerticalAdDetail } from './adApi'
import { Technical } from './AdParts'

/** What the agent runs for something that the ad does not have yet. */
export default function AgentCommand({ ad, of }: { ad: VerticalAdDetail; of: 'listening' | 'voices' | 'sheet' }) {
  const { edit, work, known } = skillPaths(ad)
  const commands = {
    listening: `python verticalad/scripts/revisao/review.py ${edit} --work ${work}`,
    voices: `python verticalad/scripts/material/speakers.py <gravação> --work ${work} [--floor -30] [--face x,y]`,
    sheet: `python verticalad/scripts/revisao/preview.py ${edit} --work ${work} --sample 12`,
  }
  return <Technical>
    <code>{commands[of]}</code>
    {of === 'sheet' && <p>Com <code>--frames 12,40</code> o agente escolhe os quadros.</p>}
    {!known && <p>A pasta de trabalho é <code>build/</code> quando existe <code>build/timing.js</code>; senão, a própria pasta do anúncio.</p>}
  </Technical>
}
