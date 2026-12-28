import { useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function App() {
  const [status, setStatus] = useState('Waking up the server, this can take about a minute…')

  useEffect(() => {
    let timer
    let attempts = 0
    let cancelled = false

    async function check() {
      try {
        const response = await fetch(`${API_URL}/health`)
        if (!response.ok) throw new Error()
        const { api, database } = await response.json()
        if (!cancelled) setStatus(`API ${api}, database ${database}`)
      } catch {
        if (cancelled) return
        attempts += 1
        if (attempts < 30) timer = setTimeout(check, 3000)
        else setStatus('The server could not be reached. Reload to try again.')
      }
    }

    check()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [])

  return (
    <main>
      <h1>AutoML report</h1>
      <p role="status">{status}</p>
    </main>
  )
}
