import { useEffect, useRef, useState } from 'react'
import { API } from '../shared/projectMedia'

/** One frame of the video. The file is only opened when the row comes near the screen, for a long library. */
export default function ProjectFrame({ project, eager }: { project: { id: string; durationSeconds: number }; eager?: boolean }) {
  const box = useRef<HTMLSpanElement>(null)
  const [near, setNear] = useState(!!eager)
  useEffect(() => {
    if (near || !box.current) return
    const observer = new IntersectionObserver(entries => { if (entries.some(entry => entry.isIntersecting)) setNear(true) }, { rootMargin: '200px' })
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [near])
  return <span className="project-frame" ref={box}>
    {near && <video key={project.id} muted playsInline preload="metadata" tabIndex={-1} onError={event => { event.currentTarget.hidden = true }}
      src={`${API}/projects/${project.id}/video#t=${Math.min(1, project.durationSeconds / 2)}`} />}
  </span>
}
