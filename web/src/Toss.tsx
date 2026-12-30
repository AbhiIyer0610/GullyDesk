import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useState } from 'react'

const FACES = ['Lightning', 'Super VL']
const SPIN = 1.8

/** The coin lands on the model that code already picked. */
export function Toss({ solver, done }: { solver?: string; done: () => void }) {
  const still = useReducedMotion()
  const [landed, setLanded] = useState(false)
  const turn = solver === FACES[1] ? 180 : 0

  useEffect(() => {
    if (!solver) return
    const spin = still ? 0 : SPIN * 1000
    const land = setTimeout(() => setLanded(true), spin)
    const leave = setTimeout(done, spin + 1600)
    return () => {
      clearTimeout(land)
      clearTimeout(leave)
    }
  }, [solver, still, done])

  return (
    <div className="fixed inset-0 z-20 flex flex-col items-center justify-center gap-8 bg-night/95 p-4 text-center">
      <p className="font-score text-3xl uppercase">The toss</p>
      <div aria-hidden className="perspective-distant">
        <motion.div
          className="relative size-40 transform-3d"
          initial={{ rotateY: 0, y: 0 }}
          animate={solver ? { rotateY: 1800 + turn, y: [0, -120, 0] } : {}}
          transition={{ duration: SPIN, ease: 'easeOut' }}
        >
          {FACES.map((face, i) => (
            <span
              key={face}
              className={`absolute inset-0 flex items-center justify-center rounded-full border-8 border-double border-night bg-amber font-score text-3xl text-night uppercase backface-hidden ${i ? 'rotate-y-180' : ''}`}
            >
              {face}
            </span>
          ))}
        </motion.div>
      </div>
      <p role="status" className="min-h-10 font-score text-4xl text-amber uppercase">
        {landed ? `${solver} solves first` : 'Coin in the air…'}
      </p>
      <button onClick={done} className="rounded px-3 py-1 text-chalk-dim underline">
        Skip
      </button>
    </div>
  )
}
