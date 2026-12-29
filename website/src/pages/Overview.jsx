import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import DemandChart from '../DemandChart.jsx'
import DownloadCsv from '../DownloadCsv.jsx'
import HourTable from '../HourTable.jsx'
import Status from '../Status.jsx'
import {
  MOST_HOURLY_DAYS, addDays, average, countDays, findLimits, findPeak, formatDate, formatDemand,
  formatFullTime, formatHour, formatHourDate, pickHours, toDays,
} from '../demand.js'
import { useResult } from '../useResult.js'

const START_DAYS = 14

function Chart({ hours, from, days }) {
  const isHourly = days <= MOST_HOURLY_DAYS
  const points = useMemo(() => (isHourly ? hours : toDays(hours)), [hours, isHourly])
  const peak = findPeak(hours)
  if (!findPeak(points)) return <p>EIA has no usable values for these days. Try other days.</p>

  return (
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
          : `The line shows the average hour of each day, because over ${MOST_HOURLY_DAYS} days were chosen.`}
        {' '}The scale does not start at zero.
      </p>
      <DemandChart points={points} first={from} days={days} isHourly={isHourly} />
    </>
  )
}

function Demand({ result }) {
  const limits = useMemo(() => findLimits(result), [result])
  const [shown, setShown] = useState(() => ({
    from: addDays(limits.last, 1 - START_DAYS), to: limits.last,
  }))
  // What is in the boxes. While a date is being typed, it can be empty or impossible for a moment
  const [typed, setTyped] = useState(shown)
  const days = countDays(shown.from, shown.to)
  const hours = useMemo(() => pickHours(result, shown.from, days), [result, shown.from, days])
  const range = `${formatDate(limits.first)} to ${formatDate(limits.last)}`

  function findProblem({ from, to }) {
    const isInside = (date) => date >= limits.first && date <= limits.last
    if (!isInside(from) || !isInside(to)) return `Choose two dates from ${range}.`
    if (from > to) return 'The From date must not be after the To date.'
    return null
  }

  function change(part) {
    const next = { ...typed, ...part }
    setTyped(next)
    if (!findProblem(next)) setShown(next) // Until then, the last good dates stay on the page
  }

  const problem = findProblem(typed)
  const rows = hours.map((point) => ({
    date_eastern: formatHourDate(point.time),
    hour_eastern: formatHour(point.time),
    hour_ending_utc: new Date(point.time).toISOString(),
    demand_mwh: point.demand,
  }))

  return (
    <section className="card">
      <h2>
        {shown.from === shown.to
          ? formatDate(shown.from)
          : `${formatDate(shown.from)} to ${formatDate(shown.to)}`}
      </h2>
      <Chart hours={hours} from={shown.from} days={days} />

      <h2>Electricity used each hour</h2>
      <p className="note">
        Choose any dates from {range}. The chart changes with them. EIA publishes zone demand late,
        often by a day or more.
      </p>
      <div className="filters">
        <label>
          From date
          <input
            type="date" value={typed.from} min={limits.first} max={limits.last}
            onChange={(event) => change({ from: event.target.value })}
          />
        </label>
        <label>
          To date
          <input
            type="date" value={typed.to} min={limits.first} max={limits.last}
            onChange={(event) => change({ to: event.target.value })}
          />
        </label>
      </div>
      {problem && <p role="alert">{problem}</p>}
      <HourTable key={`${shown.from} ${shown.to}`} hours={hours} />
      <DownloadCsv
        rows={rows} columns={Object.keys(rows[0])}
        name={`dominion-demand-${shown.from}-to-${shown.to}.csv`}
      />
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
