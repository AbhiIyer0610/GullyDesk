import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useState } from 'react'
import type { MatchEvent } from './types.ts'

type Lines = [sunny: string[], mikey: string[]]

// Stock lines: no model, no claims about how good either model is.
const LINES = {
  toss: [
    ['The coin has spoken. Let us have a tidy over.', 'Calm heads, one step at a time.'],
    ['Here we go! Pads on!', 'What a toss! I am already on my feet!'],
  ],
  reply: [
    ['A new step. Try it gently and tell us.', 'No rush. Read it once, then have a go.'],
    ['In comes the ball!', 'Ooh, fresh delivery! Give it a whack!'],
  ],
  third_umpire: [
    ['A good question saves a wasted ball.', 'Checking upstairs first. Sensible.'],
    ['Third umpire! The suspense!', 'Hold the crowd, we need details!'],
  ],
  didnt_work: [
    ['That one missed. It still tells us something.', 'Cross it off and carry on.'],
    ['Oh, the stumps are shaking!', 'Rattled! Come on, next ball!'],
  ],
  fixed: [
    ['Lovely. Note what worked for next time.', 'Well played. That is a job done.'],
    ['FIXED! Somebody light the fireworks!', 'What a finish! The gully goes wild!'],
  ],
  dead_ball: [
    ['Nothing came through. That one is not counted.', 'A quiet ball. We go again.'],
    ['Where did it go?!', 'My microphone works, promise!'],
  ],
} satisfies Record<string, Lines>

function cue(event: MatchEvent): keyof typeof LINES | undefined {
  if (event.type === 'user_report') {
    return event.data.kind === 'answer' ? undefined : event.data.kind
  }
  return event.type in LINES ? (event.type as keyof typeof LINES) : undefined
}

export function Commentators({ events }: { events: MatchEvent[] }) {
  const event = events.findLast(cue)
  const over = events.findLast((e) => e.type === 'innings_end')?.data.reason
  const quiet = over === 'stopped' || over === 'abandoned' || over === 'errors'
  const [gone, setGone] = useState(0)

  useEffect(() => {
    if (!event) return
    const timer = setTimeout(() => setGone(event.seq), 5000)
    return () => clearTimeout(timer)
  }, [event])

  const key = event && cue(event)
  const show = event && key && !quiet && gone !== event.seq

  return (
    <div
      aria-live="polite"
      className="pointer-events-none absolute inset-x-0 bottom-0 flex items-end overflow-hidden justify-between gap-3 p-2 lg:px-6"
    >
      {['Sunny.ai', 'Mikey.ai'].map((name, i) => (
        <div key={name} className="w-1/2 max-w-64">
        <AnimatePresence mode="wait">
          {show && (
            <motion.p
              key={event.seq}
              initial={{ opacity: 0, x: i ? 80 : -80, scale: 0.8 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, transition: { duration: 0.15 } }}
              transition={{ type: 'spring', delay: i * 0.3 }}
              className={`rounded-2xl border-2 bg-night px-3 py-2 text-sm shadow-lg ${i ? 'rounded-br-none border-amber' : 'rounded-bl-none border-turf'}`}
            >
              <strong className={`block font-score text-lg uppercase ${i ? 'text-amber' : 'text-turf'}`}>
                {name}
              </strong>
              {LINES[key][i][event.seq % LINES[key][i].length]}
            </motion.p>
          )}
        </AnimatePresence>
        </div>
      ))}
    </div>
  )
}
