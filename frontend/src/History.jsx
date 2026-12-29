import { useEffect, useState } from 'react'
import { api } from './api.js'
import { Reveal } from './motion.jsx'

export default function History({ token, onExpired, onOpen }) {
  const [runs, setRuns] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/runs', { token })
      .then(setRuns)
      .catch((failure) => (failure.status === 401 ? onExpired() : setError(failure.message)))
  }, [token])

  return (
    <Reveal className="panel">
      <h2>Your reports</h2>
      {error && <p role="alert">{error}</p>}
      {!runs && !error && <p role="status">Loading…</p>}
      {runs?.length === 0 && <p className="muted">None yet. Your first trained report will appear here.</p>}
      <ul className="cards">
        {runs?.map((run) => (
          <li key={run.id}>
            <button onClick={() => onOpen(run.id)}>
              {run.source}
              <small>predicting {run.target}</small>
              <small>
                {new Date(run.created_at).toLocaleString()}
                {run.status !== 'done' && ` (${run.status})`}
              </small>
            </button>
          </li>
        ))}
      </ul>
    </Reveal>
  )
}
