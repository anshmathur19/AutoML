import { useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { download, reportHtml } from './download.js'
import Report from './Report.jsx'
import reportCss from './report.css?inline'
import themeCss from './theme.css?inline'

// Each entry is a word found in the server's step message.
const STAGES = [
  ['library', 'Load the training library'],
  ['dummy', 'Train the dummy baseline'],
  ['linear', 'Train the linear model'],
  ['forest', 'Train the random forest'],
  ['columns', 'Find which columns matter'],
  ['problems', 'Check for problems'],
]

function Progress({ step }) {
  const current = STAGES.findIndex(([word]) => step.includes(word))
  return (
    <div className="panel">
      <h2>Training…</h2>
      <p role="status" className="muted">
        {step}. You can leave this page; the report will be in your list.
      </p>
      <ol className="steps">
        {STAGES.map(([word, label], i) => (
          <li key={word} className={i < current ? 'done' : i === current ? 'now' : ''}>
            {label}
          </li>
        ))}
      </ol>
    </div>
  )
}

export default function RunView({ id, token, onExpired, onBack }) {
  const [run, setRun] = useState(null)
  const [error, setError] = useState('')
  const report = useRef(null)

  async function saveHtml() {
    const { default: fonts } = await import('./fonts.js')
    const copy = report.current.cloneNode(true)
    for (const number of copy.querySelectorAll('[data-final]')) number.textContent = number.dataset.final
    const title = `${run.source}: predicting ${run.target}`
    download(`report-${run.id}.html`, reportHtml(title, copy.outerHTML, fonts + themeCss + reportCss))
  }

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
      <div className="panel actions no-print">
        <button className="ghost" onClick={onBack}>
          ← Back
        </button>
        {run?.status === 'done' && (
          <>
            <button onClick={saveHtml}>Download HTML</button>
            <button onClick={() => window.print()}>Save as PDF</button>
          </>
        )}
      </div>
      {error && (
        <p role="alert" className="panel">
          {error}
        </p>
      )}
      {!run && !error && (
        <p role="status" className="panel">
          Loading…
        </p>
      )}
      {run?.status === 'running' && <Progress step={run.step} />}
      {run?.status === 'failed' && (
        <p role="alert" className="panel warning leakage">
          {run.error}
        </p>
      )}
      {run?.status === 'done' && (
        <div className="report" ref={report}>
          <Report run={run} />
        </div>
      )}
    </>
  )
}
