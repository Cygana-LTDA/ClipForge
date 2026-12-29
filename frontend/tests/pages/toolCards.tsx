/** Every tool as a card and one as a button of the bar (tests/toolCards.test.ts). `?examples=off`: turned off by the person. */
import { createRoot } from 'react-dom/client'
import ToolButton from '../../src/sequence/tools/ToolButton'
import { ToolCards } from '../../src/sequence/tools/ToolCard'
import { adTools, tools } from '../../src/sequence/tools/tools'
import '../../src/index.css'

declare global { interface Window { ready?: boolean; opened: string[] } }
window.opened = []
const examples = new URLSearchParams(location.search).get('examples') ?? 'on'
createRoot(document.getElementById('root')!).render(<div data-examples={examples}>
  <ToolButton id="split" onClick={() => window.opened.push('split')} />
  <ToolCards tools={[...tools, ...adTools]} onOpen={tool => window.opened.push(tool.id)} />
</div>)
document.fonts.ready.then(() => { window.ready = true })
