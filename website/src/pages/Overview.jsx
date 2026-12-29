import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import DemandChart from '../DemandChart.jsx'
import DownloadCsv from '../DownloadCsv.jsx'
import Status from '../Status.jsx'
import {
  MOST_HOURLY_DAYS, addDays, average, countDays, findLimits, findPeak, formatDate, formatDemand,
  formatFullTime, formatTime, pickHours, toDays,
} from '../demand.js'
import { useResult } from '../useResult.js'

const START_DAYS = 14

function Chosen({ result, from, to }) {
  const days = countDays(from, to)
  const isHourly = days <= MOST_HOURLY_DAYS
  const hours = useMemo(() => pickHours(result, from, days), [result, from, days])
  const points = useMemo(() => (isHourly ? hours : toDays(hours)), [hours, isHourly])
  const peak = findPeak(hours)
  if (!findPeak(points)) return <p>EIA has no usable values for these days. Try other days.</p>

  const rows = points.map((point) => (isHourly
    ? { hour_ending_utc: new Date(point.time).toISOString(), demand_mwh: point.demand }
    : { date_eastern: point.date, average_mwh: point.demand && Math.round(point.demand) }))

  return (
    <>
      <h3>{from === to ? formatDate(from) : `${formatDate(from)} to ${formatDate(to)}`}</h3>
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
      <DemandChart points={points} first={from} days={days} isHourly={isHourly} />
      <h3>{isHourly ? 'Every hour' : 'Every day'}, newest first</h3>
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
      <DownloadCsv
        rows={rows} columns={Object.keys(rows[0])}
        name={`dominion-demand-${from}-to-${to}.csv`}
      />
    </>
  )
}

function Demand({ result }) {
  const limits = useMemo(() => findLimits(result), [result])
  // These can be empty or impossible for a moment, while a date is being typed
  const [from, setFrom] = useState(() => addDays(limits.last, 1 - START_DAYS))
  const [to, setTo] = useState(limits.last)
  const range = `${formatDate(limits.first)} to ${formatDate(limits.last)}`
  const isInside = (date) => date >= limits.first && date <= limits.last

  let problem = null
  if (!isInside(from) || !isInside(to)) problem = `Choose two dates from ${range}.`
  else if (from > to) problem = 'The From date must not be after the To date.'

  return (
    <section className="card">
      <h2>Choose the dates</h2>
      <p className="note">
        There is data from {range}. EIA publishes zone demand late, often by a day or more.
      </p>
      <div className="filters">
        <label>
          From
          <input
            type="date" value={from} min={limits.first} max={limits.last}
            onChange={(event) => setFrom(event.target.value)}
          />
        </label>
        <label>
          To
          <input
            type="date" value={to} min={limits.first} max={limits.last}
            onChange={(event) => setTo(event.target.value)}
          />
        </label>
      </div>
      {problem ? <p role="alert">{problem}</p> : <Chosen result={result} from={from} to={to} />}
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
