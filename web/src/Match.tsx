import { motion } from 'motion/react'
import { type FormEvent, Fragment, type ReactNode, useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { Ball, Celebration, Stumps } from './Art.tsx'
import { ADVICE, Brand, Scripted } from './Brand.tsx'
import { Caption, Commentators, useMute } from './Commentators.tsx'
import { Toss } from './Toss.tsx'
import type { EndReason, MatchEvent, ReplyKind, Verdict } from './types.ts'
import { RATED, useMatch } from './useMatch.ts'

const ENDINGS: Record<EndReason, string> = {
  fixed: 'Fixed! That’s the match winning shot.',
  balls: 'Six balls bowled. The over is done.',
  didnt_work: 'Two steps didn’t work. The over is done.',
  wickets: 'Two wickets down. The over is done.',
  stopped: 'You stopped the match.',
  abandoned: 'Match abandoned: no reply for 15 minutes.',
  errors: 'Match abandoned: something went wrong on our side.',
}

const BUTTON =
  'rounded-lg px-4 py-2 font-score text-xl uppercase focus-visible:outline-2 focus-visible:outline-amber disabled:opacity-50'

export function Match({ scripted }: { scripted: boolean }) {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const lost = useCallback(
    () => void navigate('/', { replace: true, state: { lost: true } }),
    [navigate],
  )
  const { events, send } = useMatch(id, lost)
  const newest = useRef<HTMLDivElement>(null)
  // Only a match just started from home plays the toss; a reload does not.
  const location = useLocation()
  const tossing = (location.state as { toss?: boolean } | null)?.toss === true
  const tossed = useCallback(
    () => void navigate(location.pathname, { replace: true, state: null }),
    [navigate, location.pathname],
  )

  useEffect(() => {
    newest.current?.scrollIntoView({ block: 'end' })
  }, [events.length])

  const [muted, toggleMuted] = useMute()
  // Commentary and verdicts arrive on the side and change nothing the match waits for.
  const last = events.findLast((event) => event.type !== 'commentary' && event.type !== 'verdict')
  const verdicts = events.filter((event) => event.type === 'verdict').map((event) => event.data)
  const problem = events.find((event) => event.type === 'match_start')?.data.problem
  const solver = events.find((event) => event.type === 'toss')?.data.solver
  const end = events.find((event) => event.type === 'innings_end')
  const reports = events.filter((event) => event.type === 'user_report')
  const balls = events.findLast((event) => event.ball !== null)?.ball ?? 0
  const score = [
    ['Runs', `${verdicts.reduce((runs, verdict) => runs + verdict.runs, 0)}`],
    ['Wickets', `${verdicts.filter((verdict) => verdict.outcome === 'wicket').length}/2`],
    ['Ball', `${balls}/6`],
    ['Didn’t work', `${reports.filter((e) => e.data.kind === 'didnt_work').length + events.filter(counted).length}/2`],
    ['Third umpire', `${events.filter((e) => e.type === 'third_umpire').length}/2`],
  ]

  return (
    <main className="flex h-dvh w-full flex-col">
      {tossing && <Toss solver={solver} done={tossed} />}
      {!tossing && end?.data.reason === 'fixed' && <Celebration />}
      <header className="flex flex-wrap items-center justify-between gap-3 bg-night/95 px-4 py-2 lg:px-8">
        <Link to="/">
          <Brand className="text-3xl" />
        </Link>
        {scripted && <Scripted />}
        <button
          onClick={toggleMuted}
          aria-pressed={muted}
          className={`${BUTTON} ml-auto border border-chalk/40`}
        >
          {muted ? 'Unmute' : 'Mute'}
        </button>
        {last && !end && (
          <button onClick={() => void send('stop')} className={`${BUTTON} border border-chalk/40`}>
            Stop
          </button>
        )}
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <aside
          aria-label="Scoreboard"
          className="border-y-2 border-chalk/30 bg-night/90 px-4 py-2 lg:w-80 lg:overflow-y-auto lg:border-y-0 lg:border-r-2 lg:px-8 lg:py-4"
        >
          <p className="font-score text-2xl uppercase">
            {solver && !tossing ? `${solver} won the toss and solves` : 'Tossing…'}
          </p>
          <dl className="led flex flex-wrap justify-between gap-x-3 rounded-lg border-2 border-chalk/20 px-3 py-1 lg:mt-4 lg:flex-col lg:gap-3 lg:py-3">
            {score.map(([label, value]) => (
              <div key={label} className="flex items-baseline gap-2 lg:justify-between">
                <dt className="text-sm text-chalk-dim">{label}</dt>
                <dd className="led-digits font-score text-2xl text-amber tabular-nums lg:text-5xl">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
          {problem && (
            <p className="mt-4 hidden text-sm whitespace-pre-wrap text-chalk-dim lg:block">
              {problem}
            </p>
          )}
        </aside>

        <section className="flex min-h-0 flex-1 flex-col">
          <div className="relative flex min-h-0 flex-1 flex-col">
          <div aria-live="polite" className="flex-1 space-y-3 overflow-x-hidden overflow-y-auto p-4 pb-28 lg:px-8">
            {problem && <Bubble mine text={problem} />}
            {events.map((event) => (
              <Fragment key={event.seq}>
                {counted(event) && (
                  <Note text="What you typed counts as Didn’t work." />
                )}
                <Entry
                  event={event}
                  solver={solver ?? 'The Solver'}
                  pending={event === last}
                  verdict={verdicts.find((verdict) => verdict.about === event.seq)}
                  judging={!end || RATED.includes(end.data.reason)}
                  retry={() => send('reply', { turn: event.seq, kind: 'retry' })}
                />
              </Fragment>
            ))}
            <div ref={newest} className="scroll-mb-28" />
          </div>
          {!tossing && <Commentators events={events} muted={muted} />}
          </div>

          <div className="space-y-2 border-t-2 border-chalk/30 bg-pitch/60 p-3 lg:px-8">
            {(last?.type === 'reply' || last?.type === 'third_umpire') && (
              <ReplyBox
                key={last.seq}
                question={last.type === 'third_umpire' || last.data.question}
                send={(kind, text) => send('reply', { turn: last.seq, kind, text })}
              />
            )}
            {end && RATED.includes(end.data.reason) && (
              <Rating
                given={events.find((event) => event.type === 'rating')?.data.stars}
                rate={(stars) => void send('rating', { turn: end.seq, stars })}
              />
            )}
            {end && (
              <Link to="/" className={`${BUTTON} inline-block bg-ball`}>
                New match
              </Link>
            )}
            <p className="text-xs text-chalk-dim">{ADVICE}</p>
          </div>
        </section>
      </div>
    </main>
  )
}

/** True if the Solver read the message just before as a step that failed. */
function counted(event: MatchEvent) {
  return 'counted' in event.data && event.data.counted === true
}

function Note({ text }: { text: string }) {
  return <p className="text-sm text-amber">{text}</p>
}

function Bubble({ text, mine }: { text: string; mine?: boolean }) {
  return (
    <p
      className={`w-fit max-w-[85%] rounded-lg border border-chalk/30 px-4 py-2 break-words whitespace-pre-wrap ${mine ? 'ml-auto' : ''}`}
    >
      {text}
    </p>
  )
}

const WAITING = ['is taking guard', 'is reading the pitch', 'is marking the run-up', 'is setting the field']

function Waiting({ ball, solver }: { ball: number | null; solver: string }) {
  const [step, setStep] = useState(0)

  useEffect(() => {
    const timer = setInterval(() => setStep((n) => n + 1), 2500)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="flex items-center gap-3 py-2 text-chalk-dim">
      <Ball className="animate-bounce-ball size-7" />
      <p>
        Ball {ball}: {solver} {WAITING[step % WAITING.length]}…
      </p>
    </div>
  )
}

const CALLS: Record<Verdict['outcome'], string> = {
  useful: 'Useful step',
  dot: 'Dot ball, 0 runs',
  wicket: 'Wicket!',
  third_umpire: 'No ball used',
  dead_ball: 'Dead ball, not counted',
}

/** The umpire's call on one reply. */
function Call({ verdict }: { verdict: Verdict }) {
  const { outcome, runs, practical, funky, reason } = verdict
  const wicket = outcome === 'wicket'
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      className="mt-3 flex items-center gap-3 border-t border-chalk/20 pt-3"
    >
      {wicket && <Stumps />}
      {outcome === 'useful' && (
        <p className="led-digits font-score text-4xl whitespace-nowrap text-amber">
          +{runs} <span className="text-xl uppercase">{runs === 1 ? 'run' : 'runs'}</span>
        </p>
      )}
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 font-score text-lg uppercase">
          <span className={wicket ? 'rounded bg-ball px-2' : ''}>{CALLS[outcome]}</span>
          {practical && <span className="rounded bg-turf px-2 text-night">Practical +1</span>}
          {funky && <span className="rounded bg-amber px-2 text-night">Funky +1</span>}
        </p>
        <p className="text-sm text-chalk-dim">
          {wicket && <strong className="text-chalk">Please skip this one. </strong>}
          {reason}
        </p>
      </div>
    </motion.div>
  )
}

function Card(props: {
  title: string
  colour: string
  text: string
  search?: string | null
  verdict?: Verdict
  judging?: boolean
  children?: ReactNode
}) {
  const { title, colour, text, search, verdict, judging, children } = props
  return (
    <motion.article
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      className={`relative max-w-3xl rounded-lg border-l-4 bg-pitch p-4 break-words ${colour}`}
    >
      <motion.span
        aria-hidden
        className="absolute top-2 right-2"
        initial={{ x: '40vw', y: -60, rotate: 720 }}
        animate={{ x: 0, y: [-60, 24, 0], rotate: 0 }}
        transition={{ duration: 0.7 }}
      >
        <Ball className="size-7" />
      </motion.span>
      <h2 className="font-score text-xl text-amber uppercase">{title}</h2>
      <p className="whitespace-pre-wrap">{text}</p>
      {children}
      {search && verdict?.outcome !== 'wicket' && (
        <a
          href={search}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-block text-sm text-turf underline focus-visible:outline-2 focus-visible:outline-amber"
        >
          Search this fix ↗
        </a>
      )}
      {verdict && <Call verdict={verdict} />}
      {!verdict && judging && (
        <p className="mt-3 border-t border-chalk/20 pt-3 text-sm text-chalk-dim">
          The umpire is having a look…
        </p>
      )}
    </motion.article>
  )
}

function Entry(props: {
  event: MatchEvent
  solver: string
  pending: boolean
  verdict?: Verdict
  judging: boolean
  retry: () => Promise<boolean>
}) {
  const { event, solver, pending, verdict, judging, retry } = props
  switch (event.type) {
    case 'ball_start':
      return pending ? <Waiting ball={event.ball} solver={solver} /> : null
    case 'reply':
      return (
        <Card
          title={`${event.data.free_hit ? 'Free hit · ' : ''}Ball ${event.ball}`}
          colour={event.data.free_hit ? 'border-amber ring-2 ring-amber' : 'border-ball'}
          text={event.data.text}
          search={event.data.search}
          verdict={verdict}
          judging={judging}
        />
      )
    case 'third_umpire':
      return (
        <Card
          title="Third umpire"
          colour="border-amber"
          text={event.data.text}
          verdict={verdict}
          judging={judging}
        />
      )
    case 'dead_ball':
      return <DrinksBreak message={event.data.message} retry={pending ? retry : undefined} />
    case 'user_report': {
      const { kind, text } = event.data
      const tag = { answer: '', didnt_work: 'Didn’t work. ', fixed: 'It’s fixed. ' }[kind]
      return <Bubble mine text={`${tag}${text}`.trim()} />
    }
    case 'innings_end':
      return (
        <motion.p
          initial={event.data.reason === 'fixed' ? { scale: 0.4 } : false}
          animate={{ scale: 1 }}
          transition={{ type: 'spring', bounce: 0.6 }}
          className="font-score text-3xl text-turf uppercase"
        >
          {ENDINGS[event.data.reason]}
        </motion.p>
      )
    case 'commentary':
      return <Caption line={event.data} />
    default:
      return null
  }
}

/** The Solver came up empty. The match waits here until the person asks again. */
function DrinksBreak({ message, retry }: { message: string; retry?: () => Promise<boolean> }) {
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)

  async function tap(again: () => Promise<boolean>) {
    setBusy(true)
    setFailed(false)
    if (!(await again())) {
      setFailed(true)
      setBusy(false)
    }
  }

  return (
    <Card
      title="Drinks break, still thinking"
      colour="border-turf"
      text={`${message} No ball was used, and there is nothing to type again.`}
    >
      {retry && (
        <button disabled={busy} onClick={() => void tap(retry)} className={`${BUTTON} mt-3 bg-ball`}>
          Try again
        </button>
      )}
      {retry && failed && (
        <p role="alert" className="mt-2 text-sm text-amber">
          That did not go through. Try again.
        </p>
      )}
    </Card>
  )
}

function ReplyBox(props: {
  question: boolean
  send: (kind: ReplyKind, text: string) => Promise<boolean>
}) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)

  async function send(kind: ReplyKind) {
    setBusy(true)
    setFailed(false)
    if (!(await props.send(kind, text.trim()))) {
      setFailed(true)
      setBusy(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (text.trim()) void send('answer')
  }

  return (
    <form onSubmit={submit} className="space-y-2">
      <div className="flex gap-2">
        <textarea
          aria-label="Your reply"
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) submit(event)
          }}
          maxLength={2000}
          rows={2}
          placeholder={props.question ? 'Answer the question' : 'What happened when you tried it?'}
          className="min-w-0 flex-1 resize-none rounded-lg border border-chalk/30 bg-night p-2 focus:outline-2 focus:outline-amber"
        />
        <button type="submit" disabled={busy || !text.trim()} className={`${BUTTON} bg-ball`}>
          Send
        </button>
      </div>
      <div className="flex gap-2">
        {!props.question && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void send('didnt_work')}
            className={`${BUTTON} flex-1 border border-ball sm:flex-none`}
          >
            Didn’t work
          </button>
        )}
        <button
          type="button"
          disabled={busy}
          onClick={() => void send('fixed')}
          className={`${BUTTON} flex-1 bg-turf text-night sm:flex-none`}
        >
          It’s fixed
        </button>
      </div>
      {failed && (
        <p role="alert" className="text-sm text-amber">
          That did not go through. Try again.
        </p>
      )}
    </form>
  )
}

function Rating({ given, rate }: { given?: number; rate: (stars: number) => void }) {
  if (given) return <p className="font-semibold">You rated this over {given} out of 5. Thank you.</p>
  return (
    <fieldset className="flex flex-wrap items-center gap-2">
      <legend className="mb-2 font-semibold">How good was the solution? 1 is poor, 5 is great.</legend>
      {[1, 2, 3, 4, 5].map((stars) => (
        <button key={stars} onClick={() => rate(stars)} className={`${BUTTON} border border-amber`}>
          {stars}
        </button>
      ))}
    </fieldset>
  )
}
