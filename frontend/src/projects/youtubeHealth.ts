/** What the API knows of the downloads from YouTube on this machine (docs/index.html#fonte-saude). */
export type YoutubeHealth = { status: string; message: string; statusAt?: string | null; versionMessage?: string | null }
export type Dependency = { name: string; installed: boolean; note?: string | null; health?: YoutubeHealth | null }

/** `quiet`: it works. `neutral`: nothing the user must do. `warning`: the downloads will fail. */
export type YoutubeNotice = { tone: 'quiet' | 'neutral' | 'warning'; text: string; more?: string; at?: string }

export function youtubeNotice(dependencies: Dependency[]): YoutubeNotice | null {
  const downloader = dependencies.find(item => item.name === 'yt-dlp')
  if (!downloader) return null
  if (!downloader.installed) return { tone: 'warning', text: 'O programa que baixa os vídeos não está instalado neste computador. Os links não vão baixar.' }
  const { health } = downloader
  if (!health) return downloader.note ? { tone: 'neutral', text: downloader.note } : null
  const at = health.statusAt ?? undefined
  if (health.status === 'working') return { tone: 'quiet', text: 'YouTube funcionando', at }
  if (health.status === 'outdated') return { tone: 'warning', text: health.message, more: health.versionMessage ?? undefined, at }
  // Refused, offline, unknown and whatever a newer API may say: none is a defect the user can fix here.
  return { tone: 'neutral', text: health.message, at }
}

/** The program that cuts and writes the videos is not the tested version. The API only sends a note when it differs. */
export const ffmpegNotice = (dependencies: Dependency[]): string | null =>
  dependencies.find(item => item.name === 'FFmpeg')?.note ?? null
