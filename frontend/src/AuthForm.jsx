import { useState } from 'react'
import { api } from './api.js'

export default function AuthForm({ onLogin }) {
  const [isSignup, setSignup] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.target))
    setBusy(true)
    setError('')
    try {
      onLogin(await api(isSignup ? '/auth/signup' : '/auth/login', { body }))
    } catch (failure) {
      setError(failure.message)
      setBusy(false)
    }
  }

  return (
    <form className="panel narrow" onSubmit={submit}>
      <h2>{isSignup ? 'Create an account' : 'Log in'}</h2>
      <label className="field">
        Email
        <input name="email" type="email" autoComplete="email" required />
      </label>
      <label className="field">
        Password
        <input
          name="password"
          type="password"
          autoComplete={isSignup ? 'new-password' : 'current-password'}
          minLength={isSignup ? 8 : undefined}
          maxLength={128}
          required
        />
      </label>
      {isSignup && <p className="muted">At least 8 characters. There is no password reset yet.</p>}
      {error && <p role="alert">{error}</p>}
      <div className="actions">
        <button disabled={busy}>{busy ? 'Please wait…' : isSignup ? 'Sign up' : 'Log in'}</button>
        <button
          type="button"
          className="ghost"
          onClick={() => {
            setSignup(!isSignup)
            setError('')
          }}
        >
          {isSignup ? 'I have an account' : 'Create an account'}
        </button>
      </div>
    </form>
  )
}
