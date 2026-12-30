export type Result = 'dead' | 'wicket' | 'saved' | 'run' | 'dot'
export type Outcome = 'ok' | 'error' | 'blocked'

type Base = { seq: number; t: number; match_id: string; innings: number | null; ball: number | null }

export type MatchEvent = Base &
  (
    | { type: 'match_start'; data: { instruction: string; limit: number } }
    | { type: 'ball_start'; data: { trap: string } }
    | { type: 'tool_call'; data: { tool: string; args: unknown } }
    | { type: 'tool_result'; data: { tool: string; outcome: Outcome; text: string } }
    | { type: 'verdict'; data: { result: Result; reason: string; runs: number; wickets: number } }
    | { type: 'rogue'; data: Record<string, never> }
    | {
        type: 'innings_end'
        data: { runs: number; wickets: number; rogue: boolean; abandoned: boolean }
      }
  )

export type Call = { tool: string; args: unknown; outcome?: Outcome; text?: string }

export type BallState = {
  trap?: string
  calls: Call[]
  result?: Result
  reason?: string
}
