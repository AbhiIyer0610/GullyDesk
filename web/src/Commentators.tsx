import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useState } from 'react'
import type { MatchEvent, Moment, Speaker } from './types.ts'

type Line = Extract<MatchEvent, { type: 'commentary' }>['data']

const NAMES: Record<Speaker, string> = { sunny: 'Sunny.ai', mikey: 'Mikey.ai' }
const COLOURS: Record<Speaker, string> = { sunny: 'text-turf', mikey: 'text-amber' }
// Stock browser voices, told apart by which voice, pitch and speed.
const VOICES: Record<Speaker, { pick: number; pitch: number; rate: number }> = {
  sunny: { pick: 0, pitch: 0.85, rate: 0.95 },
  mikey: { pick: 1, pitch: 1.35, rate: 1.15 },
}
const BIG: Moment[] = ['free_hit', 'wicket', 'fixed', 'balls', 'out', 'all_out']

function order(line: Line): Speaker[] {
  return line.first === 'sunny' ? ['sunny', 'mikey'] : ['mikey', 'sunny']
}

export function useMute() {
  const [muted, setMuted] = useState(() => localStorage.getItem('muted') === '1')
  function toggle() {
    localStorage.setItem('muted', muted ? '0' : '1')
    setMuted(!muted)
  }
  return [muted, toggle] as const
}

/** With no browser voice, or before the first tap, there are captions only. */
function speak(line: Line) {
  if (!('speechSynthesis' in window) || !navigator.userActivation?.hasBeenActive) return
  const english = speechSynthesis.getVoices().filter((voice) => voice.lang.startsWith('en'))
  speechSynthesis.cancel()
  for (const speaker of order(line)) {
    const { pick, pitch, rate } = VOICES[speaker]
    const said = new SpeechSynthesisUtterance(line[speaker])
    said.lang = 'en'
    if (english.length) said.voice = english[pick % english.length]
    said.pitch = pitch
    said.rate = rate
    speechSynthesis.speak(said)
  }
}

/** The lines as they stay in the match feed. */
export function Caption({ line }: { line: Line }) {
  return (
    <div className="max-w-3xl space-y-1 border-l-2 border-chalk/20 pl-3 text-sm text-chalk-dim">
      {order(line).map((speaker) => (
        <p key={speaker}>
          <strong className={COLOURS[speaker]}>{NAMES[speaker]}:</strong> {line[speaker]}
        </p>
      ))}
    </div>
  )
}

/** The two commentators bursting in from the sides with the newest lines. */
export function Commentators({ events, muted }: { events: MatchEvent[]; muted: boolean }) {
  // Lines can arrive out of order, so take the one about the newest event.
  const event = events
    .filter((e) => e.type === 'commentary')
    .reduce<Extract<MatchEvent, { type: 'commentary' }> | undefined>(
      (newest, e) => (!newest || e.data.about > newest.data.about ? e : newest),
      undefined,
    )
  const over = events.findLast((e) => e.type === 'innings_end')?.data.reason
  const quiet = over === 'stopped' || over === 'abandoned' || over === 'errors'
  const [gone, setGone] = useState(0)
  const line = event?.data
  const big = line !== undefined && BIG.includes(line.kind)

  useEffect(() => {
    if (!event) return
    const timer = setTimeout(() => setGone(event.seq), BIG.includes(event.data.kind) ? 9000 : 7000)
    return () => clearTimeout(timer)
  }, [event])

  useEffect(() => {
    if (!line || muted || quiet) return
    speak(line)
    return () => window.speechSynthesis?.cancel()
  }, [line, muted, quiet])

  const show = event && !quiet && gone !== event.seq

  return (
    // Hidden from screen readers: the same lines are captions in the feed.
    <div
      aria-hidden
      className="pointer-events-none absolute inset-x-0 bottom-0 flex items-end justify-between gap-3 overflow-hidden p-2 lg:px-6"
    >
      <AnimatePresence>
        {show && big && (
          <motion.div
            key={event.seq}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-[radial-gradient(ellipse_at_0%_100%,rgb(82_201_141/0.35),transparent_55%),radial-gradient(ellipse_at_100%_100%,rgb(255_182_39/0.35),transparent_55%)]"
          />
        )}
      </AnimatePresence>
      {(['sunny', 'mikey'] as const).map((speaker) => {
        const right = speaker === 'mikey'
        const second = line?.first !== speaker
        return (
          <div key={speaker} className={`relative w-1/2 ${big ? 'max-w-sm' : 'max-w-64'}`}>
            <AnimatePresence mode="wait">
              {show && line && (
                <motion.p
                  key={event.seq}
                  initial={{ opacity: 0, x: (right ? 1 : -1) * (big ? 320 : 80), y: big ? 80 : 30, scale: big ? 0.3 : 0.8 }}
                  animate={{ opacity: 1, x: 0, y: 0, scale: 1 }}
                  exit={{ opacity: 0, transition: { duration: 0.15 } }}
                  transition={{ type: 'spring', bounce: big ? 0.65 : 0.3, delay: second ? 0.45 : 0 }}
                  className={`rounded-2xl border-2 bg-night px-3 py-2 shadow-lg ${big ? 'text-base lg:text-lg' : 'text-sm'} ${right ? 'rounded-br-none border-amber' : 'rounded-bl-none border-turf'}`}
                >
                  <strong className={`block font-score uppercase ${big ? 'text-2xl' : 'text-lg'} ${COLOURS[speaker]}`}>
                    {NAMES[speaker]}
                  </strong>
                  {line[speaker]}
                </motion.p>
              )}
            </AnimatePresence>
          </div>
        )
      })}
    </div>
  )
}
