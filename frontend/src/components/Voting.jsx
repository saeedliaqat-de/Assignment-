import { useState } from 'react'
import { Transcript } from './Discussion.jsx'

export default function Voting({ state, connected, send }) {
  const [candidate, setCandidate] = useState('')

  function submit(event) {
    event.preventDefault()
    if (candidate) send({ type: 'vote', round: state.round, candidate })
  }

  return (
    <>
      {state.myVote ? (
        <p className="notice" role="status">Vote recorded for Player {state.myVote}. Voting stays open until the timer ends.</p>
      ) : (
        <form className="ballot" onSubmit={submit}>
          <fieldset disabled={!connected}>
            <legend>Who should be the Decision Maker?</legend>
            <div className="candidates">
              {state.players.map((seat) => (
                <label className="option" key={seat}>
                  <input type="radio" name="candidate" value={seat} checked={candidate === seat}
                    onChange={() => setCandidate(seat)} />
                  Player {seat}{seat === state.seat && ' (you)'}
                </label>
              ))}
            </div>
          </fieldset>
          <button type="submit" disabled={!connected || !candidate}>Submit vote</button>
        </form>
      )}
      {state.messages.length > 0 && (
        <details className="review">
          <summary>Review the discussion</summary>
          <Transcript messages={state.messages} seat={state.seat} />
        </details>
      )}
    </>
  )
}
