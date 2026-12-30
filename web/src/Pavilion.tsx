import { type FormEvent, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { Ball } from './Art.tsx'
import { ADVICE, Brand, Scripted } from './Brand.tsx'

const HOW = [
  ['Bring your problem', 'Wi-Fi, phone, laptop, app or printer trouble.'],
  ['Face the over', 'One step per ball, up to six.'],
  ['You decide', 'Tap It’s fixed or Didn’t work, then rate the over.'],
]

const EXAMPLES = [
  ['Wi-Fi, no internet', 'My phone shows it is connected to Wi-Fi, but nothing loads.'],
  ['Silent earbuds', 'My wireless earbuds connect, but only one side plays sound.'],
  ['Printer offline', 'My printer says offline although it is switched on.'],
  ['Slow laptop', 'My laptop has become very slow to start and to open apps.'],
  ['TV screen black', 'My TV has sound but the screen stays black.'],
]

export function Pavilion({ scripted }: { scripted: boolean }) {
  const [problem, setProblem] = useState('')
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string>()
  const navigate = useNavigate()
  const box = useRef<HTMLTextAreaElement>(null)
  const lost = (useLocation().state as { lost?: boolean } | null)?.lost

  async function start(event: FormEvent) {
    event.preventDefault()
    setStarting(true)
    setError(undefined)
    try {
      const response = await fetch('/api/matches', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ problem }),
      })
      if (!response.ok) throw new Error()
      const body = (await response.json()) as { match_id: string }
      void navigate(`/match/${body.match_id}`, { state: { toss: true } })
    } catch {
      setError('Could not start the match. Is the server running?')
      setStarting(false)
    }
  }

  return (
    <main className="flex min-h-dvh w-full flex-col gap-6 p-4 pt-14 sm:p-8 sm:pt-24 lg:px-12">
      <header className="space-y-2">
        <div className="flex items-center gap-3">
          <Brand className="text-5xl lg:text-7xl" />
          <Ball className="animate-bounce-ball size-8 lg:size-12" />
        </div>
        <p className="max-w-2xl text-chalk-dim lg:text-lg">
          Bring your tech problem. Two AI models play it out like a super over, and you decide if
          it’s fixed.
        </p>
        {scripted && (
          <div className="flex">
            <Scripted />
          </div>
        )}
        {lost && (
          <p role="alert" className="text-amber">
            That match is not available. Start a new one.
          </p>
        )}
      </header>

      <div className="grid flex-1 gap-6 lg:grid-cols-[2fr_1fr]">
        <form onSubmit={start} className="flex flex-col gap-3">
          <label htmlFor="problem" className="font-score text-2xl uppercase">
            What’s the trouble?
          </label>
          <ul aria-label="Example problems" className="flex flex-wrap gap-2">
            {EXAMPLES.map(([label, text]) => (
              <li key={label}>
                <button
                  type="button"
                  onClick={() => {
                    setProblem(text)
                    box.current?.focus()
                  }}
                  className="rounded-full border border-turf/60 bg-pitch px-3 py-1 text-sm hover:border-turf hover:text-turf focus-visible:outline-2 focus-visible:outline-amber"
                >
                  {label}
                </button>
              </li>
            ))}
          </ul>
          <textarea
            ref={box}
            id="problem"
            value={problem}
            onChange={(event) => setProblem(event.target.value)}
            maxLength={2000}
            required
            placeholder="Example: My laptop is on the Wi-Fi but no page will load."
            className="min-h-40 w-full flex-1 resize-none rounded-lg border border-chalk/30 bg-pitch p-4 text-lg focus:outline-2 focus:outline-amber"
          />
          <p className="text-sm text-chalk-dim">Do not include personal details. {ADVICE}</p>
          <button
            type="submit"
            disabled={starting || !problem.trim()}
            className="rounded-lg bg-ball px-8 py-3 font-score text-2xl uppercase focus-visible:outline-2 focus-visible:outline-amber disabled:opacity-50 sm:self-start"
          >
            {starting ? 'Starting…' : 'Fix it →'}
          </button>
          {error && (
            <p role="alert" className="text-amber">
              {error}
            </p>
          )}
        </form>

        <ol className="grid content-stretch gap-3">
          {HOW.map(([title, text], index) => (
            <li key={title} className="flex items-center gap-4 rounded-lg bg-pitch p-4">
              <span className="font-score text-5xl text-amber">{index + 1}</span>
              <span>
                <strong className="block">{title}</strong>
                <span className="text-chalk-dim">{text}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </main>
  )
}
