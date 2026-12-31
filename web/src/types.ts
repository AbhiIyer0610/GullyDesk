export type EndReason = 'fixed' | 'balls' | 'didnt_work' | 'stopped' | 'abandoned' | 'errors'
export type ReplyKind = 'answer' | 'didnt_work' | 'fixed'

type Envelope = { seq: number; ball: number | null }

export type MatchEvent = Envelope &
  (
    | { type: 'match_start'; data: { problem: string } }
    | { type: 'toss'; data: { solver: string } }
    | { type: 'ball_start'; data: Record<string, never> }
    | { type: 'dead_ball'; data: { message: string } }
    | { type: 'reply'; data: { text: string; dot: boolean; search: string | null; free_hit?: true; counted?: true } }
    | { type: 'third_umpire'; data: { text: string; counted?: true } }
    | { type: 'user_report'; data: { kind: ReplyKind; text: string } }
    | { type: 'innings_end'; data: { reason: EndReason; counted?: true } }
    | { type: 'rating'; data: { stars: number } }
  )
