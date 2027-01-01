import { useEffect, useState } from 'react'
import type { MatchEvent } from './types.ts'

/** Ends after which there is something to rate. */
export const RATED = ['fixed', 'balls', 'didnt_work', 'wickets']

export function useMatch(matchId: string, onLost: () => void) {
  const [events, setEvents] = useState<MatchEvent[]>([])

  useEffect(() => {
    // The browser reconnects by itself and resumes from the last event it saw.
    const source = new EventSource(`/api/matches/${matchId}/events`)
    // After the rating, wait for the line about the ending before closing.
    let ending = 0
    let rated = false
    let told = false
    source.onmessage = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as MatchEvent
      setEvents((seen) => (event.seq > (seen.at(-1)?.seq ?? 0) ? [...seen, event] : seen))
      const over = event.type === 'innings_end' && !RATED.includes(event.data.reason)
      if (event.type === 'innings_end') ending = event.seq
      if (event.type === 'rating') rated = true
      if (event.type === 'commentary' && event.data.about === ending) told = true
      if (over || (rated && told)) source.close()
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
