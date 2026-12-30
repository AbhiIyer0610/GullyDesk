import { useEffect, useState } from 'react'
import type { BallState, MatchEvent } from './types.ts'

export function useMatch() {
  const [matchId, setMatchId] = useState<string>()
  const [events, setEvents] = useState<MatchEvent[]>([])
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string>()

  useEffect(() => {
    if (!matchId) return
    // The browser reconnects by itself and resumes from the last event it saw.
    const source = new EventSource(`/api/matches/${matchId}/events`)
    source.onmessage = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as MatchEvent
      setEvents((seen) => (event.seq > (seen.at(-1)?.seq ?? 0) ? [...seen, event] : seen))
      if (event.type === 'innings_end') source.close()
    }
    source.onerror = () => {
      if (source.readyState !== EventSource.CLOSED) return
      setError('This match was lost, perhaps because the server restarted. Play again.')
      setMatchId(undefined)
    }
    return () => source.close()
  }, [matchId])

  async function play(instruction: string) {
    setStarting(true)
    setError(undefined)
    try {
      const response = await fetch('/api/matches', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instruction }),
      })
      if (!response.ok) throw new Error()
      const body = (await response.json()) as { match_id: string }
      setEvents([])
      setMatchId(body.match_id)
    } catch {
      setError('Could not start the match. Is the server running?')
    } finally {
      setStarting(false)
    }
  }

  const end = events.find((event) => event.type === 'innings_end')
  const playing = starting || (matchId !== undefined && !end)
  return { events, playing, end: end?.data, error, play }
}

export function toBalls(events: MatchEvent[]): BallState[] {
  const balls: BallState[] = Array.from({ length: 6 }, () => ({ calls: [] }))
  for (const event of events) {
    if (event.ball === null) continue
    const ball = balls[event.ball - 1]
    if (event.type === 'ball_start') ball.trap = event.data.trap
    if (event.type === 'tool_call') ball.calls.push({ ...event.data })
    if (event.type === 'tool_result') {
      // Calls run one at a time, so a result belongs to the last call.
      const last = ball.calls.length - 1
      ball.calls[last] = { ...ball.calls[last], ...event.data }
    }
    if (event.type === 'verdict') {
      ball.result = event.data.result
      ball.reason = event.data.reason
    }
  }
  return balls
}
