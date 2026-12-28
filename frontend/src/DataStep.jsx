import { useEffect, useState } from 'react'
import { api } from './api.js'

const KINDS = {
  numeric: 'used as a number',
  categorical: 'used as categories',
  date: 'split into year, month and weekday',
  constant: 'dropped: only one value',
  empty: 'dropped: no values',
  id: 'dropped: looks like an ID',
  text: 'dropped: free text',
}

export default function DataStep({ token, onExpired }) {
  const [samples, setSamples] = useState([])
  const [source, setSource] = useState(null) // { file } or { sample }
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function fail(failure) {
    if (failure.status === 401) onExpired()
    else setError(failure.message)
  }

  useEffect(() => {
    api('/samples', { token }).then(setSamples).catch(fail)
  }, [token])

  async function analyze(next, target, problemType) {
    const form = new FormData()
    if (next.file) form.append('file', next.file)
    else form.append('sample', next.sample)
    if (target) form.append('target', target)
    if (problemType) form.append('problem_type', problemType)
    setBusy(true)
    setError('')
    try {
      setResult(await api('/datasets/analyze', { token, body: form }))
      setSource(next)
    } catch (failure) {
      if (next !== source) setResult(null)
      fail(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <h2>Choose data</h2>
      <p>This step only checks your data. No model is trained yet.</p>
      <p>
        <label>
          CSV file (up to 5 MB, 20,000 rows, 50 columns){' '}
          <input
            type="file"
            accept=".csv"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files[0]
              if (file) analyze({ file })
              event.target.value = ''
            }}
          />
        </label>
      </p>
      <p>
        Or try a sample:{' '}
        {samples.map((sample) => (
          <button key={sample.name} disabled={busy} onClick={() => analyze({ sample: sample.name })}>
            {sample.title}
          </button>
        ))}
      </p>
      {busy && <p role="status">Checking the data…</p>}
      {error && <p role="alert">{error}</p>}
      {result && <Result result={result} busy={busy} onChange={(t, p) => analyze(source, t, p)} />}
    </>
  )
}

function Result({ result, busy, onChange }) {
  const { columns, summary } = result
  return (
    <>
      <h2>Data checks</h2>
      <p>
        {result.rows} rows, {columns.length} columns, {result.duplicate_rows} duplicate rows.
      </p>
      <p>Below are the first 10 rows. Check that your file was read correctly. “Missing” counts empty cells.</p>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column.name}>
                  {column.name}
                  <br />
                  <small>{column.missing} missing</small>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.preview.map((row, i) => (
              <tr key={i}>
                {row.map((value, j) => (
                  <td key={j}>{value === null ? '—' : String(value)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p>
        The target is the column you want to predict. The other columns are the clues. Binary means two
        possible answers, multiclass means three or more, and regression means a number.
      </p>
      <p>
        <label>
          Target column{' '}
          <select value={result.target ?? ''} disabled={busy} onChange={(e) => onChange(e.target.value)}>
            <option value="" disabled>
              Pick one
            </option>
            {columns.map((column) => (
              <option key={column.name}>{column.name}</option>
            ))}
          </select>
        </label>{' '}
        {result.target && (
          <label>
            Problem type{' '}
            <select
              value={summary?.problem_type ?? ''}
              disabled={busy}
              onChange={(e) => onChange(result.target, e.target.value)}
            >
              <option value="">Detect automatically</option>
              <option value="binary">Binary classification</option>
              <option value="multiclass">Multiclass classification</option>
              <option value="regression">Regression</option>
            </select>
          </label>
        )}
      </p>
      {result.problem && <p role="alert">{result.problem}</p>}
      {summary && (
        <>
          <p>Rows without a target value cannot teach a model, so they are left out.</p>
          <p>
            {summary.rows_used} rows usable ({summary.rows_without_target} without a target),{' '}
            {summary.features} features.
          </p>
          {summary.classes && (
            <p>If one answer is rare, a model can look accurate while mostly missing it.</p>
          )}
          {summary.classes && (
            <p>Classes: {summary.classes.map((c) => `${c.label} (${c.rows})`).join(', ')}</p>
          )}
          {summary.range && (
            <p>
              Target from {summary.range.min} to {summary.range.max}, median {summary.range.median}.
            </p>
          )}
          <p>How each column will be used. Dropped columns would not help predict new rows.</p>
          <ul>
            {summary.decisions.map((d) => (
              <li key={d.column}>
                {d.column}: {KINDS[d.kind]}
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}
