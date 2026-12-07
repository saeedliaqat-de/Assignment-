import { useEffect, useState } from 'react'
import Discussion from './components/Discussion.jsx'
import Lobby from './components/Lobby.jsx'
import Results from './components/Results.jsx'
import Voting from './components/Voting.jsx'
import { useSession } from './useSession.js'

const stages = ['Lobby', 'Round 1', 'Round 2', 'Results']

function Timer({ endsAt, offset }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const interval = setInterval(() => setNow(Date.now()), 200)
    return () => clearInterval(interval)
  }, [])

  const seconds = Math.max(0, Math.ceil((Date.parse(endsAt) - now - offset) / 1000))
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
  return <div className="timer"><span>Time remaining</span><strong role="timer">{clock}</strong></div>
}

function SeatList({ state }) {
  return (
    <aside className="panel seats">
      <h2>Players</h2>
      <ul>
        {state.players.map((seat) => (
          <li key={seat}><span className="avatar" aria-hidden="true">{seat}</span>
            Player {seat}{seat === state.seat && <strong>You</strong>}
          </li>
        ))}
      </ul>
    </aside>
  )
}

export default function App() {
  const { active, state, status, error, send, join, leave } = useSession()
  const connected = status === 'connected'
  const closed = status === 'closed'
  const step = state?.phase === 'results' ? 3 : (state?.round ?? 0)
  const inRound = state?.phase === 'discussion' || state?.phase === 'voting'

  return (
    <>
      <header className="site-header"><div className="layout wordmark">Group Decision Experiment</div></header>
      <main className="layout">
        {active && !closed && (
          <ol className="steps" aria-label="Session progress">
            {stages.map((label, index) => (
              <li key={label} aria-current={step === index ? 'step' : undefined}>{label}</li>
            ))}
          </ol>
        )}
        {active && !connected && !closed && (
          <p className="notice" role="status">{status === 'reconnecting' ? 'Reconnecting…' : 'Joining…'}</p>
        )}
        {error && <p className="notice error" role="alert">{error}</p>}
        {closed && <button className="secondary" onClick={leave}>Back to start</button>}
        {!active && <Lobby join={join} />}
        {!closed && state?.phase === 'waiting' && <Lobby seat={state.seat} leave={leave} />}
        {!closed && inRound && (
          <div className="room">
            <section className="panel round">
              <div className="round-heading">
                <div><p className="label">Round {state.round} of 2</p>
                  <h1>{state.phase === 'discussion' ? 'Discussion' : 'Voting'}</h1>
                </div>
                <Timer key={`${state.round}-${state.phase}`} endsAt={state.phaseEndsAt} offset={state.clockOffset} />
              </div>
              {state.phase === 'discussion'
                ? <Discussion key={state.round} state={state} connected={connected} send={send} />
                : <Voting key={state.round} state={state} connected={connected} send={send} />}
            </section>
            <SeatList state={state} />
          </div>
        )}
        {!closed && state?.phase === 'results' && <Results state={state} leave={leave} />}
      </main>
    </>
  )
}
