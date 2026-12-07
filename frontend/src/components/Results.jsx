export default function Results({ state, leave }) {
  const { winner, totals, selectionMethod } = state.result

  return (
    <section className="panel results">
      <div className="winner">
        <span className="avatar" aria-hidden="true">{winner}</span>
        <div><p className="label">Decision Maker</p><h1>Player {winner}{winner === state.seat && ' (you)'}</h1></div>
      </div>
      <table>
        <caption>Combined votes from both rounds</caption>
        <thead><tr><th scope="col">Player</th><th scope="col">Votes</th></tr></thead>
        <tbody>
          {state.players.map((seat) => (
            <tr key={seat} className={seat === winner ? 'selected' : undefined}>
              <th scope="row">Player {seat}</th><td>{totals[seat]}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {selectionMethod === 'tie_break' && <p>A random draw broke the tie between the players with the most votes.</p>}
      {selectionMethod === 'no_ballots' && <p>No votes were cast. A random draw selected the Decision Maker.</p>}
      <button className="secondary" onClick={leave}>Back to start</button>
    </section>
  )
}
