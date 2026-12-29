import { CountUp, Reveal } from './motion.jsx'

const MODELS = { dummy: 'Dummy baseline', linear: 'Linear model', random_forest: 'Random forest' }
const METRICS = {
  macro_f1: 'Macro F1',
  accuracy: 'Accuracy',
  balanced_accuracy: 'Balanced accuracy',
  roc_auc: 'ROC AUC',
  rmse: 'RMSE',
  mae: 'MAE',
  r2: 'R²',
}
const DROPPED = { constant: 'only one value', empty: 'no values', id: 'looks like an ID', text: 'free text' }
const number = (value) => Number(value.toPrecision(4)).toString()

export default function Report({ run }) {
  // Reports saved before Phase 6 have no explanations.
  const { data, summary, models, warnings, importance, coefficients, changes } = run.report
  const metrics = Object.keys(models.results[0].test)
  const dropped = summary.decisions.filter((d) => DROPPED[d.kind])
  const missing = data.columns.filter((c) => c.missing > 0)
  const regression = models.metric === 'rmse'

  const best = models.results.find((result) => result.model === models.winner)
  const largest = Math.max(...(importance ?? []).map((item) => item.drop), 0)

  return (
    <>
      <Reveal className="panel title-band">
        <p className="kicker">Model report</p>
        <h2>
          {run.source}: predicting {run.target}
        </h2>
        <p>Run on {new Date(run.created_at).toLocaleString()}</p>
      </Reveal>

      <div className="stats">
        <Reveal className="panel">
          <CountUp value={summary.rows_used} />
          rows used for a {summary.problem_type} problem
        </Reveal>
        <Reveal className="panel">
          <span className="stat">{MODELS[models.winner].split(' ')[0]}</span>
          winner: {MODELS[models.winner].toLowerCase()}
        </Reveal>
        <Reveal className="panel">
          <CountUp value={best.cv_mean} format={number} />
          cross-validation {METRICS[models.metric]}
        </Reveal>
      </div>

      {warnings?.map((w) => (
        <Reveal key={w.message} className={`panel warning ${w.code}`}>
          {w.message}
        </Reveal>
      ))}
      {warnings?.length === 0 && (
        <Reveal className="panel">
          None of the checks found a problem. That does not prove the model is reliable.
        </Reveal>
      )}

      <Reveal className="panel">
        <h3>Model comparison</h3>
        <p>
          <strong>Winner: {MODELS[models.winner]}.</strong> It had the {regression ? 'lowest error' : 'best score'}{' '}
          in cross-validation on the {models.train_rows} training rows.
        </p>
        <p className="muted">
          {regression
            ? 'For RMSE and MAE, lower is better. For R², higher is better; 0 is no better than guessing the average.'
            : 'Higher is better for every score; 1 is perfect. Macro F1 counts every class equally.'}
        </p>
        <div className="table-wrap">
          <table className="scores">
            <thead>
              <tr>
                <th>Model</th>
                <th>Cross-validation {METRICS[models.metric]}</th>
                {metrics.map((metric) => (
                  <th key={metric}>Test {METRICS[metric]}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {models.results.map((result) => (
                <tr key={result.model} className={result.model === models.winner ? 'winner' : ''}>
                  <th>
                    {MODELS[result.model]}
                    {result.model === models.winner && ' ★'}
                  </th>
                  <td data-label={`Cross-validation ${METRICS[models.metric]}`}>
                    {number(result.cv_mean)} ± {number(result.cv_std)}
                  </td>
                  {metrics.map((metric) => (
                    <td key={metric} data-label={`Test ${METRICS[metric]}`}>
                      {number(result.test[metric])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted">
          The test scores come from {models.test_rows} rows that played no part in training or in choosing the
          winner. The dummy baseline ignores the data, so a useful model must clearly beat it.
        </p>
      </Reveal>

      {importance && (
        <Reveal className="panel">
          <h3>Which columns mattered</h3>
          {importance.length === 0 ? (
            <p>The dummy baseline won, and it uses no columns.</p>
          ) : (
            <>
              <p className="muted">
                For the {MODELS[models.winner].toLowerCase()}: how much the test {METRICS[models.metric]} got
                worse when one column was shuffled. Near zero means the model barely used it. Columns that carry
                the same information can each look less important. A negative number means shuffling happened to
                help, which is chance.
              </p>
              <ol className="bars">
                {importance.map((item) => (
                  <li key={item.column}>
                    <span>{item.column}</span>
                    <div className="bar">
                      <span style={{ width: `${largest > 0 ? (Math.max(item.drop, 0) / largest) * 100 : 0}%` }} />
                    </div>
                    <span>{number(item.drop)}</span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </Reveal>
      )}

      {coefficients && (
        <Reveal className="panel">
          <h3>Linear model weights</h3>
          <p className="muted">
            The strongest links the linear model found. They are associations, not causes. For number columns, the
            weight is per one standard deviation.
          </p>
          <ul className="plain">
            {coefficients.map((c) => (
              <li key={c.feature}>
                {c.feature}: {number(c.weight)}
                {c.toward !== null ? ` toward “${c.toward}”` : c.weight >= 0 ? ' (raises it)' : ' (lowers it)'}
              </li>
            ))}
          </ul>
        </Reveal>
      )}

      {changes?.length > 0 && (
        <Reveal className="panel">
          <h3>Changes made to your data</h3>
          <ul className="plain">
            {changes.map((change) => (
              <li key={change}>{change}</li>
            ))}
          </ul>
        </Reveal>
      )}

      <Reveal className="panel">
        <h3>Data checks</h3>
        <ul className="plain">
          <li>
            {data.rows} rows, {data.columns.length} columns, {data.duplicate_rows} duplicate rows{changes && ' removed'}
          </li>
          <li>
            {summary.problem_type} problem, {summary.rows_used} rows used ({summary.rows_without_target} without a
            target)
          </li>
          <li>
            Missing values: {missing.length ? missing.map((c) => `${c.name} (${c.missing})`).join(', ') : 'none'}
          </li>
          <li>
            Dropped columns:{' '}
            {dropped.length ? dropped.map((d) => `${d.column} (${DROPPED[d.kind]})`).join(', ') : 'none'}
          </li>
          {summary.classes && <li>Classes: {summary.classes.map((c) => `${c.label} (${c.rows})`).join(', ')}</li>}
        </ul>
      </Reveal>
    </>
  )
}
