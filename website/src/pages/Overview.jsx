import { Link } from 'react-router'
import DemandChart from '../DemandChart.jsx'
import Status from '../Status.jsx'
import { formatDemand, formatTime, toPoints } from '../demand.js'
import { useResult } from '../useResult.js'

export default function Overview() {
  const { result, failed } = useResult('demand.json')
  const points = result ? toPoints(result.rows) : []

  return (
    <>
      <h1>Electricity demand in Dominion&rsquo;s zone</h1>
      <section className="card">
        <h2>The last 14 days of data</h2>
        {!points.length && <Status failed={failed} />}
        {points.length > 0 && (
          <>
            <p className="note">
              Megawatthours used each hour, Eastern time. The scale does not start at zero.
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
      <p><Link to="/demand-growth">See how much demand has grown since 2019</Link></p>
    </>
  )
}
