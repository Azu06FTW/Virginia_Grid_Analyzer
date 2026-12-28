import { useEffect, useState } from 'react'
import DemandChart from './DemandChart.jsx'
import { formatDemand, formatTime, toPoints } from './demand.js'

export default function App() {
  const [result, setResult] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}data/demand.json`)
      .then((reply) => {
        if (!reply.ok) throw new Error(`HTTP ${reply.status}`)
        return reply.json()
      })
      .then(setResult)
      .catch(() => setFailed(true))
  }, [])

  const points = result ? toPoints(result.rows) : []

  return (
    <main>
      <h1>Virginia Grid Intelligence Platform</h1>
      <section className="card">
        <h2>Electricity demand in Dominion&rsquo;s zone</h2>
        {failed && <p role="alert">The data could not be loaded. Please try again later.</p>}
        {!failed && !points.length && <p>Loading…</p>}
        {points.length > 0 && (
          <>
            <p className="note">
              Megawatthours used each hour, last 14 days of data, Eastern time. The scale does not
              start at zero.
            </p>
            <DemandChart points={points} />
            <p className="note">
              Data up to {formatTime(Date.parse(result.data_up_to))}. EIA publishes zone demand
              late, often by a day or more.
            </p>
            <details>
              <summary>Show the numbers as a table</summary>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr><th>Hour ending (Eastern)</th><th>Demand</th></tr>
                  </thead>
                  <tbody>
                    {points.toReversed().map((point) => (
                      <tr key={point.time}>
                        <td>{formatTime(point.time)}</td>
                        <td>{point.demand === null ? 'Missing' : formatDemand(point.demand)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
      </section>
      <footer>
        <p>
          Source: <a href="https://www.eia.gov/opendata/">U.S. Energy Information Administration</a>.
          Dominion&rsquo;s zone (DOM) covers parts of Virginia and North Carolina, not all of
          Virginia.
        </p>
        <p>A student portfolio project. Not an official or operational tool.</p>
      </footer>
    </main>
  )
}
