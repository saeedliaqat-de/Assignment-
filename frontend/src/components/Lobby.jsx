import { useEffect, useState } from 'react'

export default function Lobby({ seat, join, leave }) {
  const [unavailable, setUnavailable] = useState(false)

  useEffect(() => {
    if (seat) return
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then((response) => setUnavailable(!response.ok))
      .catch((error) => {
        if (error.name !== 'AbortError') setUnavailable(true)
      })
    return () => controller.abort()
  }, [seat])

  return (
    <section className="panel lobby">
      {seat && <p className="label">You are Player {seat}</p>}
      <h1>{seat ? 'Waiting for players' : 'Choose a Decision Maker'}</h1>
      <p className="intro">
        {seat
          ? 'Keep this tab open. The discussion starts when your group is ready.'
          : 'Discuss who should make a decision on behalf of your group in a future experiment. You’ll chat and vote in two rounds.'}
      </p>
      {!seat && unavailable && <p className="notice" role="status">The experiment server is currently unavailable.</p>}
      {seat
        ? <button className="secondary" onClick={leave}>Leave waiting room</button>
        : <button onClick={join}>Join session</button>}
    </section>
  )
}
