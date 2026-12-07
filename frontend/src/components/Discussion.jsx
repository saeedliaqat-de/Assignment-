import { useEffect, useRef, useState } from 'react'

export function Transcript({ messages, seat }) {
  const list = useRef(null)

  useEffect(() => {
    list.current.scrollTop = list.current.scrollHeight
  }, [messages.length])

  return (
    <div className="transcript" ref={list} role="log" aria-label="Discussion messages" tabIndex={0}>
      {messages.length === 0 && <p className="empty">No messages yet. You can start the discussion.</p>}
      {messages.map((message, index) => (
        <article className="message" key={index}>
          <span className="avatar" aria-hidden="true">{message.seat}</span>
          <div>
            <h3>Player {message.seat}{message.seat === seat && <span> · You</span>}</h3>
            <p>{message.text}</p>
          </div>
        </article>
      ))}
    </div>
  )
}

export default function Discussion({ state, connected, send }) {
  const [text, setText] = useState('')

  function submit(event) {
    event.preventDefault()
    if (text.trim() && send({ type: 'chat', round: state.round, text })) setText('')
  }

  return (
    <>
      {state.round === 2 && <p className="notice" role="status">Round 1 complete.</p>}
      <Transcript messages={state.messages} seat={state.seat} />
      <form className="composer" onSubmit={submit}>
        <label className="visually-hidden" htmlFor="message">Chat message</label>
        <input id="message" placeholder="Write a message…" maxLength={500} value={text} disabled={!connected}
          onChange={(event) => setText(event.target.value)} />
        <button type="submit" disabled={!connected || !text.trim()}>Send</button>
      </form>
    </>
  )
}
