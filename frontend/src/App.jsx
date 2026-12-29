import { useEffect, useState } from 'react'
import { api } from './api.js'
import AuthForm from './AuthForm.jsx'
import DataStep from './DataStep.jsx'
import History from './History.jsx'
import RunView from './RunView.jsx'

const TOKEN_KEY = 'token'

export default function App() {
  const [email, setEmail] = useState(null)
  const [ready, setReady] = useState(false)
  const [runId, setRunId] = useState(null)
  const [status, setStatus] = useState('Waking up the server, this can take about a minute…')

  useEffect(() => {
    let timer
    let attempts = 0
    let cancelled = false

    async function start() {
      try {
        const token = localStorage.getItem(TOKEN_KEY)
        if (token) {
          const user = await api('/auth/me', { token })
          if (!cancelled) setEmail(user.email)
        } else {
          await api('/health')
        }
        if (!cancelled) setReady(true)
      } catch (failure) {
        if (cancelled) return
        if (failure.status === 401) {
          localStorage.removeItem(TOKEN_KEY)
          setReady(true)
          return
        }
        attempts += 1
        if (attempts < 30) timer = setTimeout(start, 3000)
        else setStatus('The server could not be reached. Reload to try again.')
      }
    }

    start()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [])

  function logIn(session) {
    localStorage.setItem(TOKEN_KEY, session.token)
    setEmail(session.email)
  }

  function logOut() {
    localStorage.removeItem(TOKEN_KEY)
    setEmail(null)
    setRunId(null)
  }

  return (
    <main>
      <h1 className="no-print">AutoML report</h1>
      {!ready && <p role="status">{status}</p>}
      {ready && !email && <AuthForm onLogin={logIn} />}
      {ready && email && (
        <>
          <div className="no-print">
            <p>Logged in as {email}</p>
            <button onClick={logOut}>Log out</button>
          </div>
          {runId && (
            <RunView
              key={runId}
              id={runId}
              token={localStorage.getItem(TOKEN_KEY)}
              onExpired={logOut}
              onBack={() => setRunId(null)}
            />
          )}
          {/* Hidden, not removed, so the chosen data is still there on return. */}
          <div hidden={runId !== null}>
            <DataStep token={localStorage.getItem(TOKEN_KEY)} onExpired={logOut} onStarted={setRunId} />
          </div>
          {!runId && <History token={localStorage.getItem(TOKEN_KEY)} onExpired={logOut} onOpen={setRunId} />}
        </>
      )}
    </main>
  )
}
