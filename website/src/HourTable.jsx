import { useState } from 'react'
import { formatDemand, formatHour, formatHourDate } from './demand.js'

const STEP = 31 * 24 // Showing all 70,000 hours at once would freeze the page

/** What was used in every hour, oldest first. */
export default function HourTable({ hours }) {
  const [count, setCount] = useState(STEP)
  return (
    <>
      <div className="table-scroll">
        <table className="hours">
          <thead>
            <tr><th>Date</th><th>Hour (Eastern)</th><th>Electricity used</th></tr>
          </thead>
          <tbody>
            {hours.slice(0, count).map((point) => (
              <tr key={point.time}>
                <td>{formatHourDate(point.time)}</td>
                <td>{formatHour(point.time)}</td>
                <td>{point.demand === null ? 'Missing' : formatDemand(point.demand)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {hours.length > count && (
        <p className="note">
          Showing the first {count.toLocaleString('en-US')} of{' '}
          {hours.length.toLocaleString('en-US')} hours.{' '}
          <button type="button" onClick={() => setCount(count + STEP)}>Show more hours</button>
        </p>
      )}
    </>
  )
}
