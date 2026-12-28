import { useEffect, useState } from 'react'
import { api } from './api.js'
import AuthForm from './AuthForm.jsx'
import DataStep from './DataStep.jsx'

const TOKEN_KEY = 'token'

export default function App() {
  const [email, setEmail] = useState(null)
  const [ready, setReady] = useState(false)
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
  }

  return (
    <main>
      <h1>AutoML report</h1>
      {!ready && <p role="status">{status}</p>}
      {ready && !email && <AuthForm onLogin={logIn} />}
      {ready && email && (
        <>
          <p>Logged in as {email}</p>
          <button onClick={logOut}>Log out</button>
          <DataStep token={localStorage.getItem(TOKEN_KEY)} onExpired={logOut} />
        </>
      )}
    </main>
  )
}
