import './tools.css'
import { toolIcons } from './toolIcons'
import type { ToolIconName } from './toolIcons'

export default function ToolIcon({ name }: { name: ToolIconName }) {
  return <svg className="tool-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={toolIcons[name]} /></svg>
}
