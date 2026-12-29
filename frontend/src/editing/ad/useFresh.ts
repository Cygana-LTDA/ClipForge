import { useEffect, useState } from 'react'
import { readFileStamp } from './adApi'

/**
 * The address of a video of the ad, another one when the agent has made its file again: at the same address the browser goes on showing the one that it
 * has. Asked when the video opens and each time the ad is read again (`turn`).
 */
export function useFresh(address: string | null, turn: number) {
  const [stamps, setStamps] = useState<Record<string, { first: string; now: string }>>({})
  useEffect(() => {
    if (!address) return
    const controller = new AbortController()
    readFileStamp(address, controller.signal).then(stamp => {
      if (stamp && !controller.signal.aborted) setStamps(current => ({ ...current, [address]: { first: current[address]?.first ?? stamp, now: stamp } }))
    }).catch(() => { /* The video itself says when it does not open. */ })
    return () => controller.abort()
  }, [address, turn])
  const seen = address ? stamps[address] : undefined
  return address && seen && seen.now !== seen.first ? `${address}${address.includes('?') ? '&' : '?'}file=${encodeURIComponent(seen.now)}` : address
}
