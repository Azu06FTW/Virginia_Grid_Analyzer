import { useState } from 'react'
import Status from '../Status.jsx'
import { formatDay, formatShortTime, formatTime } from '../demand.js'
import { formatShare, judge, nameDatasets } from '../health.js'
import { useResult } from '../useResult.js'

const showTime = (text) => formatTime(Date.parse(text))

function Result({ passed, children }) {
  return <td className={passed ? 'passed' : 'failed'}>{passed ? '✓' : '✗'} {children}</td>
}

function Health({ health }) {
  const [now] = useState(() => Date.now())
  const { age, late, allPassed } = judge(health, now)
  const { runs, series, tests, revisions, outside_checks: outside } = health
  const worked = runs.total - runs.problems.length
  const sum = (key) => tests.reduce((total, test) => total + test[key], 0)

  return (
    <>
      <p className={late || !allPassed ? 'lead warning' : 'lead'}>
        <strong>Updated {age}.</strong>{' '}
        {late && 'The daily update is late, so the numbers on this site may be out of date. '}
        {allPassed
          ? 'Every check passed.'
          : 'A check failed. The tables below show which one.'}
      </p>

      <section className="card">
        <h2>How fresh and complete is the data?</h2>
        <p className="note">Eastern time. Received and usable are shares of all hours since January 2019.</p>
        <div className="table-wide">
          <table>
            <thead>
              <tr><th>Data</th><th>Up to</th><th>Received</th><th>Usable</th></tr>
            </thead>
            <tbody>
              {series.map((row) => (
                <tr key={row.name}>
                  <th scope="row">{row.name}</th>
                  <td>{formatShortTime(Date.parse(row.up_to))}</td>
                  <td>{formatShare(row.present)}</td>
                  <td>{formatShare(row.usable)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">
          EIA publishes zone demand a day or more late. Usable means that the value looks right.
          Values that cannot be right are kept, but marked and left out of the charts.
        </p>
      </section>

      <section className="card">
        <h2>Is the collector running?</h2>
        <p className="note">
          It should run every hour. Since {formatDay(Date.parse(runs.first_at))}, up to the last{' '}
          {health.days} days:
        </p>
        <dl className="tiles">
          <div><dt>Runs</dt><dd>{runs.total}</dd></div>
          <div><dt>Fully worked</dt><dd>{worked}</dd></div>
          <div><dt>Hours without a run</dt><dd>{runs.missed_hours}</dd></div>
        </dl>
        {runs.problems.length > 0 && (
          <>
            <p>
              When one source fails, the others are still saved, and the next run asks for the same
              days again.
            </p>
            <div className="table-scroll">
              <table>
                <thead><tr><th>Run (Eastern)</th><th>What failed</th></tr></thead>
                <tbody>
                  {runs.problems.map((problem) => (
                    <tr key={problem.at}>
                      <td>{showTime(problem.at)}</td>
                      <td>{nameDatasets(problem.failed)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="card">
        <h2>Does it match outside sources?</h2>
        <p className="note">
          Run by hand, last on {formatDay(Date.parse(outside.checked_at))}. The tests below cannot
          catch data that looks fine but is wrong. These can.
        </p>
        <table>
          <thead><tr><th>Comparison</th><th>Result</th></tr></thead>
          <tbody>
            {outside.checks.map((check) => (
              <tr key={check.name}>
                <th scope="row">{check.name}</th>
                <Result passed={check.passed}>{check.result}</Result>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Tests in every update</h2>
        <p>
          <strong>{sum('passed')} of {sum('total')} passed.</strong> If one fails, nothing new is
          published and this site keeps its last good numbers. So a failure shows up here as an old
          update time, not as a failed test.
        </p>
        <details>
          <summary>Show what is tested</summary>
          <table>
            <thead><tr><th>Rule</th><th>Passed</th></tr></thead>
            <tbody>
              {tests.map((test) => (
                <tr key={test.rule}>
                  <th scope="row">{test.rule}</th>
                  <Result passed={test.passed === test.total}>{test.passed} of {test.total}</Result>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>

      <section className="card">
        <h2>Has EIA changed its numbers?</h2>
        <p>
          {revisions.total === 0
            ? 'Not in any value collected so far. '
            : `Yes, ${revisions.total.toLocaleString('en-US')} times, last seen on ${
              formatDay(Date.parse(revisions.last_seen))}. `}
          {revisions.largest_percent !== null
            && `The largest change was ${revisions.largest_percent}%. `}
          EIA can correct a value after publishing it. When it does, this site uses the new value
          and keeps the old one on record.
        </p>
      </section>
    </>
  )
}

export default function DataHealth() {
  const { result, failed } = useResult('health.json')
  return (
    <>
      <h1>Can this data be trusted?</h1>
      {result ? <Health health={result} /> : <Status failed={failed} />}
    </>
  )
}
