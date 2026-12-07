import { useEffect, useRef, useState } from 'react'

const seatKey = 'group-experiment-seat'

export function useSession() {
  const [active, setActive] = useState(() => Boolean(sessionStorage.getItem(seatKey)))
  const [state, setState] = useState(null)
  const [status, setStatus] = useState('connecting')
  const [error, setError] = useState('')
  const socket = useRef(null)

  useEffect(() => {
    if (!active) return
    let disposed = false
    let retryTimer
    let delay = 300

    function connect() {
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      const connection = new WebSocket(`${protocol}//${location.host}/ws`)
      socket.current = connection
      connection.onopen = () => {
        connection.send(JSON.stringify({ type: 'join', token: sessionStorage.getItem(seatKey) }))
      }
      connection.onmessage = ({ data }) => {
        if (disposed) return
        const message = JSON.parse(data)
        if (message.type === 'joined') {
          sessionStorage.setItem(seatKey, message.token)
        } else if (message.type === 'state') {
          setState({ ...message, clockOffset: Date.parse(message.serverTime) - Date.now() })
          setStatus('connected')
          delay = 300
        } else if (message.type === 'error') {
          setError(message.message)
        }
      }
      connection.onclose = ({ code }) => {
        if (disposed) return
        if (code === 4001 || code === 1008) {
          setStatus('closed')
          setError(code === 4001 ? 'This seat is open in another tab.' : 'This seat could not connect.')
          return
        }
        setStatus('reconnecting')
        retryTimer = setTimeout(connect, delay)
        delay = Math.min(delay * 2, 3000)
      }
    }

    connect()
    return () => {
      disposed = true
      clearTimeout(retryTimer)
      socket.current?.close()
      socket.current = null
    }
  }, [active])

  function send(action) {
    if (status !== 'connected' || socket.current?.readyState !== WebSocket.OPEN) return false
    setError('')
    socket.current.send(JSON.stringify(action))
    return true
  }

  function leave() {
    sessionStorage.removeItem(seatKey)
    setActive(false)
    setState(null)
    setError('')
    setStatus('connecting')
  }

  return { active, state, status, error, send, leave, join: () => setActive(true) }
}
