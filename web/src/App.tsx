import { MotionConfig } from 'motion/react'
import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { Ground } from './Art.tsx'
import { Match } from './Match.tsx'
import { Pavilion } from './Pavilion.tsx'

function App() {
  const [live, setLive] = useState<boolean>()

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json() as Promise<{ live: boolean }>)
      .then((health) => setLive(health.live))
      .catch(() => setLive(undefined))
  }, [])

  const scripted = live === false

  return (
    <MotionConfig reducedMotion="user">
      <Ground />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Pavilion scripted={scripted} />} />
          <Route path="/match/:id" element={<Match scripted={scripted} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </MotionConfig>
  )
}

export default App
