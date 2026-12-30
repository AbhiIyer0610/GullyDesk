import { useEffect, useState } from 'react'
import type { MatchEvent } from './types.ts'

/** Ends after which there is something to rate. */
export const RATED = ['fixed', 'balls', 'didnt_work']

export function useMatch(matchId: string, onLost: () => void) {
  const [events, setEvents] = useState<MatchEvent[]>([])

  useEffect(() => {
    // The browser reconnects by itself and resumes from the last event it saw.
    const source = new EventSource(`/api/matches/${matchId}/events`)
    source.onmessage = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as MatchEvent
      setEvents((seen) => (event.seq > (seen.at(-1)?.seq ?? 0) ? [...seen, event] : seen))
      const over = event.type === 'innings_end' && !RATED.includes(event.data.reason)
      if (over || event.type === 'rating') source.close()
    }
    source.onerror = () => {
      if (source.readyState === EventSource.CLOSED) onLost()
    }
    return () => source.close()
  }, [matchId, onLost])

  /** True if the server took it. */
  async function send(path: 'reply' | 'rating' | 'stop', body: object = {}) {
    try {
      const response = await fetch(`/api/matches/${matchId}/${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      return response.ok && ((await response.json()) as { accepted: boolean }).accepted
    } catch {
      return false
    }
  }

  return { events, send }
}
