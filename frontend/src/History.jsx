import { useEffect, useState } from 'react'
import { api } from './api.js'

export default function History({ token, onExpired, onOpen }) {
  const [runs, setRuns] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/runs', { token })
      .then(setRuns)
      .catch((failure) => (failure.status === 401 ? onExpired() : setError(failure.message)))
  }, [token])

  return (
    <>
      <h2>Your reports</h2>
      {error && <p role="alert">{error}</p>}
      {!runs && !error && <p role="status">Loading…</p>}
      {runs?.length === 0 && <p>None yet.</p>}
      <ul>
        {runs?.map((run) => (
          <li key={run.id}>
            <button onClick={() => onOpen(run.id)}>
              {run.source}: predicting {run.target}
            </button>{' '}
            {new Date(run.created_at).toLocaleString()}
            {run.status !== 'done' && ` (${run.status})`}
          </li>
        ))}
      </ul>
    </>
  )
}
