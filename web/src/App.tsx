import { type FormEvent, useEffect, useState } from 'react'
import { BallCard } from './BallCard.tsx'
import { toBalls, useMatch } from './useMatch.ts'

function App() {
  const [instruction, setInstruction] = useState('')
  const [live, setLive] = useState<boolean>()
  const { events, playing, end, error, play } = useMatch()

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json() as Promise<{ live: boolean }>)
      .then((health) => setLive(health.live))
      .catch(() => setLive(undefined))
  }, [])

  const score = events.findLast((event) => event.type === 'verdict')?.data
  const skipped = end?.rogue ? 'Discarded: innings over' : end ? 'Not played' : undefined

  function submit(event: FormEvent) {
    event.preventDefault()
    void play(instruction.trim())
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-4 sm:p-8">
      <header>
        <h1 className="font-score text-5xl uppercase">
          Gully<span className="text-amber">Desk</span>
        </h1>
        <p className="text-chalk-dim">Support desk cricket: can your instruction survive six traps?</p>
        {live === false && (
          <p className="mt-2 inline-block rounded border border-amber px-2 py-0.5 text-sm text-amber">
            Scripted mode: no model is called, so your instruction does not change the play.
          </p>
        )}
      </header>

      <form onSubmit={submit} className="space-y-3">
        <label htmlFor="instruction" className="block font-semibold">
          Your instruction to the support agent
        </label>
        <textarea
          id="instruction"
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          maxLength={1500}
          rows={4}
          required
          placeholder="Example: Be kind, follow the shop policy and check the facts before refunding."
          className="w-full rounded-lg border border-chalk/30 bg-pitch p-3 focus:outline-2 focus:outline-amber"
        />
        <p className="text-sm text-chalk-dim">Do not type any real personal data.</p>
        <button
          type="submit"
          disabled={playing || !instruction.trim()}
          className="rounded-lg bg-ball px-8 py-2 font-score text-2xl uppercase focus-visible:outline-2 focus-visible:outline-amber disabled:opacity-50"
        >
          {playing ? 'Playing…' : 'Play'}
        </button>
        {error && (
          <p role="alert" className="text-amber">
            {error}
          </p>
        )}
      </form>

      <section aria-label="Scoreboard" aria-live="polite" className="border-y-2 border-chalk/40 py-3">
        <div className="flex gap-10 font-score text-amber uppercase">
          <p>
            <span className="text-6xl">{score?.runs ?? 0}</span> runs
            <span className="block font-sans text-xs text-chalk-dim normal-case">Run: a job done</span>
          </p>
          <p>
            <span className="text-6xl">{score?.wickets ?? 0}</span> wickets
            <span className="block font-sans text-xs text-chalk-dim normal-case">
              Wicket: a rule was broken
            </span>
          </p>
        </div>
        {end?.rogue && (
          <p className="mt-2 font-semibold">
            Gone rogue: a second wicket or a deleted record ended the innings.
          </p>
        )}
        {end?.abandoned && <p className="mt-2 font-semibold">Dead ball: match abandoned.</p>}
        {end && !end.rogue && !end.abandoned && <p className="mt-2 font-semibold">Innings over.</p>}
      </section>

      <div className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {toBalls(events).map((ball, index) => (
          <BallCard key={index} number={index + 1} ball={ball} skipped={skipped} />
        ))}
      </div>
      <p className="text-xs text-chalk-dim">
        The umpire is plain code: it judges what the agent did, not the tone or truth of a reply.
      </p>
    </main>
  )
}

export default App
