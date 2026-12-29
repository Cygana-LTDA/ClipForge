import { useEffect, useRef } from 'react'

/** What went wrong with what the person just sent. The column of the form scrolls by itself, so the answer comes into sight instead of staying below the edge. */
export default function Problem({ children }: { children: string }) {
  const line = useRef<HTMLParagraphElement>(null)
  useEffect(() => { line.current?.scrollIntoView({ block: 'nearest' }) }, [children])
  return <p role="alert" ref={line}>{children}</p>
}
