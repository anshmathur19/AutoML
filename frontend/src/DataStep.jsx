import { useEffect, useState } from 'react'
import { api } from './api.js'
import { Reveal } from './motion.jsx'

const KINDS = {
  numeric: 'used as a number',
  categorical: 'used as categories',
  date: 'split into year, month and weekday',
  constant: 'dropped: only one value',
  empty: 'dropped: no values',
  id: 'dropped: looks like an ID',
  text: 'dropped: free text',
}

const DROPPED = ['constant', 'empty', 'id', 'text']

export default function DataStep({ token, onExpired, onStarted }) {
  const [samples, setSamples] = useState([])
  const [source, setSource] = useState(null) // { file } or { sample }
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [over, setOver] = useState(false)

  function fail(failure) {
    if (failure.status === 401) onExpired()
    else setError(failure.message)
  }

  useEffect(() => {
    api('/samples', { token }).then(setSamples).catch(fail)
  }, [token])

  function formFor(next, target, problemType) {
    const form = new FormData()
    if (next.file) form.append('file', next.file)
    else form.append('sample', next.sample)
    if (target) form.append('target', target)
    if (problemType) form.append('problem_type', problemType)
    return form
  }

  async function start() {
    setBusy(true)
    setError('')
    try {
      const form = formFor(source, result.target, result.summary.problem_type)
      onStarted((await api('/runs', { token, body: form })).id)
    } catch (failure) {
      fail(failure)
    } finally {
      setBusy(false)
    }
  }

  async function analyze(next, target, problemType) {
    const form = formFor(next, target, problemType)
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

  function pick(file) {
    if (file && !busy) analyze({ file })
  }

  return (
    <>
      <Reveal className="panel">
        <h2>Choose data</h2>
        <p className="muted">This step only checks your data. No model is trained yet.</p>
        <label
          className={over ? 'drop over' : 'drop'}
          onDragOver={(event) => {
            event.preventDefault()
            setOver(true)
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(event) => {
            event.preventDefault()
            setOver(false)
            pick(event.dataTransfer.files[0])
          }}
        >
          <strong>Drop a CSV here, or click to choose</strong>
          Up to 5 MB, 20,000 rows, 50 columns
          <input
            type="file"
            accept=".csv"
            disabled={busy}
            onChange={(event) => {
              pick(event.target.files[0])
              event.target.value = ''
            }}
          />
        </label>
        <p className="kicker">Or try a sample</p>
        <ul className="cards">
          {samples.map((sample) => (
            <li key={sample.name}>
              <button disabled={busy} onClick={() => analyze({ sample: sample.name })}>
                {sample.title}
              </button>
            </li>
          ))}
        </ul>
        {busy && <p role="status">Working…</p>}
        {!result?.summary && error && <p role="alert">{error}</p>}
      </Reveal>
      {result && <Result result={result} busy={busy} onChange={(t, p) => analyze(source, t, p)} />}
      {result?.summary && (
        <div className="panel actions">
          <button disabled={busy} onClick={start}>
            Train the models
          </button>
          <span className="muted">This can take up to 2.5 minutes for large files.</span>
          {error && <p role="alert">{error}</p>}
        </div>
      )}
    </>
  )
}

function Result({ result, busy, onChange }) {
  const { columns, summary } = result
  const kinds = Object.fromEntries((summary?.decisions ?? []).map((d) => [d.column, d.kind]))
  const isDropped = (name) => DROPPED.includes(kinds[name])
  const numeric = columns.map((_, j) => result.preview.every((row) => row[j] === null || typeof row[j] === 'number'))
  const cell = (name) => (isDropped(name) ? 'dropped' : '')
  const note = (name) => {
    if (!summary) return null
    return name === result.target ? 'target' : KINDS[kinds[name]]
  }
  return (
    <Reveal className="panel">
      <h2>Data checks</h2>
      <p>
        {result.rows} rows, {columns.length} columns, {result.duplicate_rows} duplicate rows removed.
      </p>
      <p className="muted">
        Check that your file was read correctly. “Missing” counts empty cells.
      </p>
      {result.changes.length > 0 && (
        <>
          <h3>Changes made to your data</h3>
          <ul className="plain">
            {result.changes.map((change) => (
              <li key={change}>{change}</li>
            ))}
          </ul>
        </>
      )}
      {/* Phones show this list instead of the table. */}
      <ul className="column-cards">
        {columns.map((column, j) => (
          <li key={column.name} className={cell(column.name)}>
            <strong>{column.name}</strong>
            <span>
              {column.missing} missing{note(column.name) && ` · ${note(column.name)}`}
            </span>
            <span>
              e.g.{' '}
              {result.preview
                .slice(0, 3)
                .map((row) => (row[j] === null ? '—' : String(row[j])))
                .join(', ')}
            </span>
          </li>
        ))}
      </ul>
      <div className="table-wrap data-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column.name} className={cell(column.name)}>
                  {column.name}
                  <small>{column.missing} missing</small>
                  <small>{note(column.name)}</small>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.preview.map((row, i) => (
              <tr key={i}>
                {row.map((value, j) => (
                  <td key={j} className={`${cell(columns[j].name)} ${numeric[j] ? 'num' : ''}`}>
                    {value === null ? '—' : String(value)}
                  </td>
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
          <div className="columns">
            <ColumnList title="Used" items={summary.decisions.filter((d) => !isDropped(d.column))} />
            <ColumnList title="Dropped" items={summary.decisions.filter((d) => isDropped(d.column))} />
          </div>
          <p>Dropped columns would not help predict new rows. They are greyed out in the table above.</p>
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
        </>
      )}
    </Reveal>
  )
}

function ColumnList({ title, items }) {
  return (
    <section>
      <h3>
        {title} ({items.length})
      </h3>
      {items.length === 0 ? (
        <p>None</p>
      ) : (
        <ul>
          {items.map((d) => (
            <li key={d.column}>
              {d.column}: {KINDS[d.kind]}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
