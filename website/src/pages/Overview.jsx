import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import DayPicker from '../DayPicker.jsx'
import DemandChart from '../DemandChart.jsx'
import DownloadCsv from '../DownloadCsv.jsx'
import Status from '../Status.jsx'
import {
  MOST_HOURLY_DAYS, addDays, average, countDays, findLimits, findPeak, formatDate, formatDemand,
  formatFullTime, formatTime, pickHours, toDays,
} from '../demand.js'
import { useResult } from '../useResult.js'

const START_DAYS = 14

function Demand({ result }) {
  const limits = useMemo(() => findLimits(result), [result])
  const [choice, setChoice] = useState(() => ({
    first: addDays(limits.last, 1 - START_DAYS), days: START_DAYS, typed: String(START_DAYS),
  }))
  const { first } = choice
  const days = Math.min(choice.days, countDays(first, limits.last))
  const last = addDays(first, days - 1)
  const isHourly = days <= MOST_HOURLY_DAYS
  const hours = useMemo(() => pickHours(result, first, days), [result, first, days])
  const points = useMemo(() => (isHourly ? hours : toDays(hours)), [hours, isHourly])
  const peak = findPeak(hours)
  const rows = points.map((point) => (isHourly
    ? { hour_ending_utc: new Date(point.time).toISOString(), demand_mwh: point.demand }
    : { date_eastern: point.date, average_mwh: point.demand && Math.round(point.demand) }))

  return (
    <section className="card">
      <h2>Choose the days to see</h2>
      <p className="note">
        Any days from {formatDate(limits.first)} to {formatDate(limits.last)}. EIA publishes zone
        demand late, often by a day or more.
      </p>
      <DayPicker limits={limits} choice={choice} onChange={setChoice} />
      <h3 aria-live="polite">
        {days === 1 ? formatDate(first) : `${formatDate(first)} to ${formatDate(last)}`}
        {' '}({days.toLocaleString('en-US')} {days === 1 ? 'day' : 'days'})
      </h3>
      {days < choice.days && (
        <p className="note">The data ends on {formatDate(limits.last)}, so fewer days are shown.</p>
      )}
      {!findPeak(points) && <p>EIA has no usable values for these days. Try other days.</p>}
      {findPeak(points) && (
        <>
          <dl className="tiles">
            <div><dt>Average hour</dt><dd>{formatDemand(average(hours))}</dd></div>
            <div>
              <dt>Highest hour, ending {formatFullTime(peak.time)}</dt>
              <dd>{formatDemand(peak.demand)}</dd>
            </div>
          </dl>
          <p className="note">
            {isHourly
              ? 'Megawatthours used each hour, Eastern time.'
              : `The average hour of each day, in megawatthours. Choose ${MOST_HOURLY_DAYS} days or fewer to see every hour.`}
            {' '}The scale does not start at zero.
          </p>
          <DemandChart points={points} first={first} days={days} isHourly={isHourly} />
          <details key={`${first} ${days}`}>
            <summary>Show the numbers as a table</summary>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>{isHourly ? 'Hour ending (Eastern)' : 'Day'}</th>
                    <th>{isHourly ? 'Demand' : 'Average hour'}</th>
                  </tr>
                </thead>
                <tbody>
                  {points.toReversed().map((point) => (
                    <tr key={point.time}>
                      <td>{isHourly ? formatTime(point.time) : formatDate(point.date)}</td>
                      <td>{point.demand === null ? 'Missing' : formatDemand(point.demand)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <DownloadCsv
            rows={rows} columns={Object.keys(rows[0])}
            name={`dominion-demand-${first}-to-${last}.csv`}
          />
        </>
      )}
    </section>
  )
}

export default function Overview() {
  const { result, failed } = useResult('demand-hours.json')
  return (
    <>
      <h1>Electricity demand in Dominion&rsquo;s zone</h1>
      {result ? <Demand result={result} /> : <Status failed={failed} />}
      <p><Link to="/demand-growth">See how much demand has grown since 2019</Link></p>
    </>
  )
}
