import { useEffect, useState } from 'react'
import { api } from './api.js'
import Report from './Report.jsx'

export default function RunView({ id, token, onExpired, onBack }) {
  const [run, setRun] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let timer
    let cancelled = false

    async function poll() {
      try {
        const next = await api(`/runs/${id}`, { token })
        if (cancelled) return
        setRun(next)
        setError('')
        if (next.status === 'running') timer = setTimeout(poll, 3000)
      } catch (failure) {
        if (cancelled) return
        if (failure.status === 401) return onExpired()
        setError(failure.message)
        // A restarting server is unreachable for a while; keep asking.
        if (failure.status !== 404) timer = setTimeout(poll, 5000)
      }
    }

    poll()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [id, token])

  return (
    <>
      <p>
        <button onClick={onBack}>Back</button>
      </p>
      {error && <p role="alert">{error}</p>}
      {!run && !error && <p role="status">Loading…</p>}
      {run?.status === 'running' && (
        <p role="status">{run.step}… You can leave this page; the report will be in your list.</p>
      )}
      {run?.status === 'failed' && <p role="alert">{run.error}</p>}
      {run?.status === 'done' && <Report run={run} />}
    </>
  )
}
