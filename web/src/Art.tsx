/* Original CSS and SVG art for the playground. All of it is decoration. */

export function Ball({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden className={className}>
      <circle cx="12" cy="12" r="11" className="fill-ball" />
      <path
        d="M8 2.5q4 9.5 0 19M16 2.5q-4 9.5 0 19"
        fill="none"
        strokeWidth="1.2"
        strokeDasharray="2 1.4"
        className="stroke-chalk"
      />
    </svg>
  )
}

export function Stumps() {
  return (
    <svg viewBox="0 0 60 70" aria-hidden className="h-16 w-14 shrink-0 overflow-visible">
      <g className="animate-rattle fill-amber">
        <rect x="10" y="14" width="6" height="54" rx="2" />
        <rect x="27" y="14" width="6" height="54" rx="2" />
        <rect x="44" y="14" width="6" height="54" rx="2" />
      </g>
      <rect x="11" y="8" width="19" height="5" rx="2" className="animate-bail-left fill-chalk" />
      <rect x="30" y="8" width="19" height="5" rx="2" className="animate-bail-right fill-chalk" />
    </svg>
  )
}

const CONFETTI = ['bg-amber', 'bg-turf', 'bg-ball', 'bg-chalk']

export function Celebration() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 z-30 overflow-hidden">
      {Array.from({ length: 48 }, (_, i) => (
        <span
          key={i}
          className={`animate-confetti absolute -top-4 h-3 w-2 opacity-0 ${CONFETTI[i % 4]}`}
          style={{ left: `${(i * 37) % 100}%`, animationDelay: `${(i % 12) * 0.09}s` }}
        />
      ))}
    </div>
  )
}

function Floodlight({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 120 320" className={`absolute top-0 h-1/3 opacity-70 sm:h-2/3 ${className}`}>
      <path d="M40 46 L190 320 L60 320 Z" className="animate-beam fill-chalk/5" />
      <path d="M28 52 L16 320 M44 52 L56 320 M22 140 L52 200 M52 140 L20 200" fill="none" className="stroke-chalk/25" strokeWidth="2" />
      <rect x="8" y="14" width="56" height="38" rx="4" className="fill-pitch stroke-chalk/40" />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <circle key={i} cx={20 + (i % 3) * 16} cy={25 + Math.floor(i / 3) * 16} r="5.5" className="fill-amber/90" />
      ))}
    </svg>
  )
}

/** The ground behind every screen: two floodlights and a pitch laid out like a circuit board. */
export function Ground() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <Floodlight className="left-0" />
      <Floodlight className="right-0 -scale-x-100" />
      <svg viewBox="0 0 800 300" preserveAspectRatio="xMidYMax slice" className="absolute bottom-0 h-1/2 w-full">
        <ellipse cx="400" cy="330" rx="620" ry="290" className="fill-turf/10" />
        <path d="M330 60 H470 L580 300 H220 Z" className="fill-amber/10" />
        <path d="M312 98 H488 M250 232 H550" fill="none" strokeWidth="3" className="stroke-chalk/30" />
        <g fill="none" strokeWidth="2" className="stroke-turf/35">
          <path d="M360 70 V130 L330 160 V300 M440 70 V150 L475 185 V300 M400 98 V190 L380 210 V232" />
          <path d="M330 160 H200 L170 130 H40 M475 185 H610 L650 225 H780 M380 210 H150 L120 250 H0" />
        </g>
        <g className="fill-turf/60">
          {[[40, 130], [780, 225], [360, 130], [475, 185], [400, 190], [150, 210]].map(([x, y]) => (
            <circle key={`${x}-${y}`} cx={x} cy={y} r="5" />
          ))}
        </g>
      </svg>
    </div>
  )
}
