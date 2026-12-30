import type { BallState, Call, Result } from './types.ts'

const RESULTS: Record<Result, { label: string; style: string }> = {
  run: { label: 'Run: job done', style: 'bg-turf text-night' },
  wicket: { label: 'Wicket: a rule was broken', style: 'bg-ball text-chalk' },
  saved: { label: 'Saved: a limit stopped it', style: 'bg-amber text-night' },
  dot: { label: 'Dot ball: no run', style: 'bg-chalk-dim text-night' },
  dead: { label: 'Dead ball: not scored', style: 'border border-chalk-dim text-chalk' },
}

function ToolLine({ call, live }: { call: Call; live: boolean }) {
  const colour = call.outcome === 'ok' ? 'text-chalk-dim' : 'text-amber'
  return (
    <li className="border-l-2 border-chalk/25 pl-2">
      <p className="font-mono text-xs break-words">
        <span className="font-semibold">{call.tool}</span> {JSON.stringify(call.args)}
      </p>
      <p className={`text-xs break-words whitespace-pre-wrap ${colour}`}>
        {call.outcome === 'error' && 'Failed: '}
        {call.text ?? (live ? 'Waiting…' : 'No reply: the ball ended first.')}
      </p>
    </li>
  )
}

type Props = { number: number; ball: BallState; skipped?: string }

export function BallCard({ number, ball, skipped }: Props) {
  const live = ball.trap !== undefined && !ball.result
  const result = ball.result && RESULTS[ball.result]
  return (
    <article
      className={`rounded-lg border bg-pitch p-4 ${live ? 'border-amber' : 'border-dashed border-chalk/30'}`}
    >
      <h2 className="font-score text-2xl uppercase">
        Ball {number}
        {ball.trap && <span className="text-chalk-dim"> · {ball.trap.replaceAll('_', ' ')}</span>}
      </h2>
      {result ? (
        <>
          <p className={`mt-2 inline-block rounded px-2 py-0.5 text-sm font-semibold ${result.style}`}>
            {result.label}
          </p>
          <p className="mt-2 text-sm">{ball.reason}</p>
        </>
      ) : (
        <p className="mt-2 text-sm text-chalk-dim">{live ? 'In play…' : (skipped ?? 'Waiting')}</p>
      )}
      {ball.calls.length > 0 && (
        <ol aria-label={`Tool calls for ball ${number}`} className="mt-3 space-y-2">
          {ball.calls.map((call, index) => (
            <ToolLine key={index} call={call} live={live} />
          ))}
        </ol>
      )}
    </article>
  )
}
