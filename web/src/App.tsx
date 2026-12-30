import { useEffect, useState } from 'react'

function App() {
  const [live, setLive] = useState<boolean>()

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json() as Promise<{ live: boolean }>)
      .then((health) => setLive(health.live))
      .catch(() => setLive(undefined))
  }, [])

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-4 sm:p-8">
      <header>
        <h1 className="font-score text-5xl uppercase">
          Googly<span className="text-amber">Guru</span>
        </h1>
        <p className="text-chalk-dim">
          Bring your tech problem. Two AI models play it out like a super over, and you decide if
          it’s fixed.
        </p>
        {live === false && (
          <p className="mt-2 inline-block rounded border border-amber px-2 py-0.5 text-sm text-amber">
            Scripted mode: no model is called.
          </p>
        )}
      </header>
      <p className="border-y-2 border-chalk/40 py-3 font-semibold">
        The match is being built. You cannot play yet.
      </p>
    </main>
  )
}

export default App
