import { useState } from 'react'
import DownloadCsv from '../DownloadCsv.jsx'
import Status from '../Status.jsx'
import WeatherChart from '../WeatherChart.jsx'
import { formatDemand } from '../demand.js'
import {
  MEASURES, beyondWeather, describeChange, describeGap, formatChange, rankZones, toBars,
} from '../growth.js'
import { useResult } from '../useResult.js'

const HOME = 'DOM'
const EXPLAINED = {
  average: 'the average hour of the year',
  peak: 'the highest hour of the year',
  base_load: 'the level demand stays above 95% of the time',
  overnight: 'the average from midnight to 5 a.m.',
}

function Growth({ result }) {
  const [selected, setSelected] = useState(HOME)
  const [measure, setMeasure] = useState('average')
  const { areas, weather, first_year: first, last_year: last } = result
  const zone = areas.find((area) => area.area === selected)
  const home = areas.find((area) => area.area === HOME)
  const nextZone = rankZones(areas, 'average').find((area) => area.area !== HOME)
  const total = areas.find((area) => !area.is_zone)
  const leftOut = areas.filter((area) => area[measure] === null)
  const byName = areas.toSorted((a, b) => a.name.localeCompare(b.name))

  return (
    <>
      <p className="lead">
        From {first} to {last}, average demand in Dominion&rsquo;s zone{' '}
        <strong>{describeChange(home.average)}</strong>. Among the other zones, the largest rise
        was in {nextZone.name}, where it {describeChange(nextZone.average)}. In all of PJM, the
        regional grid that Dominion belongs to, it {describeChange(total.average)}.
      </p>

      <section className="card">
        <h2>Is it just the weather?</h2>
        <p className="note">
          Average megawatthours per hour in Dominion&rsquo;s zone. The blue line was measured. The
          gray line never happened. It is an estimate of what people would have used in each
          year&rsquo;s weather with the habits of {first}.
        </p>
        <WeatherChart rows={weather} />
        <p>
          In {last}, real use was <strong>{describeGap(beyondWeather(weather))}</strong> the
          estimate. The estimate already includes that year&rsquo;s temperatures, so they do not
          explain the gap.
        </p>
        <details>
          <summary>Show the numbers as a table</summary>
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th>Year</th><th>Really used</th><th>Estimate</th><th>Difference</th></tr>
              </thead>
              <tbody>
                {weather.map((row) => (
                  <tr key={row.year}>
                    <td>{row.year}</td>
                    <td>{formatDemand(row.actual_mwh)}</td>
                    <td>{formatDemand(row.expected_mwh)}</td>
                    <td>{formatChange(row.actual_mwh / row.expected_mwh - 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">
            The two {first} numbers differ because one is measured and the other is estimated. To
            test the method, no day of {first} was compared with days from its own month. A small
            difference means that the method works.
          </p>
          <DownloadCsv
            rows={weather} columns={['year', 'actual_mwh', 'expected_mwh']}
            name="dominion-demand-and-weather.csv"
          />
        </details>
      </section>

      <section className="card">
        <h2>Compare the zones</h2>
        <div className="filters">
          <label>
            Zone
            <select value={selected} onChange={(event) => setSelected(event.target.value)}>
              {byName.map(({ area, name }) => <option key={area} value={area}>{name}</option>)}
            </select>
          </label>
          <label>
            Measure
            <select value={measure} onChange={(event) => setMeasure(event.target.value)}>
              {Object.entries(MEASURES).map(([key, label]) => (
                <option key={key} value={key}>{label}</option>
              ))}
            </select>
          </label>
        </div>
        <dl className="tiles">
          {Object.entries(MEASURES).map(([key, label]) => (
            <div key={key}><dt>{label}</dt><dd>{formatChange(zone[key])}</dd></div>
          ))}
        </dl>
        <table className="bars">
          <caption>
            Change in {EXPLAINED[measure]}, {first} to {last}, not adjusted for weather
          </caption>
          <thead className="visually-hidden">
            <tr><th>Zone</th><th>Bar</th><th>Change</th></tr>
          </thead>
          <tbody>
            {toBars(rankZones(areas, measure), measure).map((row) => (
              <tr key={row.area} className={row.area === selected ? 'selected' : undefined}>
                <th scope="row">{row.name}</th>
                <td className="track" aria-hidden="true">
                  <span className="bar" style={{ left: `${row.left}%`, width: `${row.width}%` }} />
                </td>
                <td>{formatChange(row[measure])}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {leftOut.length > 0 && (
          <p className="note">
            Left out, because too many of its hours cannot be
            trusted: {leftOut.map((area) => area.name).join(', ')}.
          </p>
        )}
        <DownloadCsv
          rows={areas} columns={['area', 'name', ...Object.keys(MEASURES)]}
          name="demand-growth-by-zone.csv"
        />
      </section>

      <section className="card">
        <h2>What this does not show</h2>
        <ul>
          <li>
            <strong>Who used the power.</strong> Growth that is strongest at night fits data
            centers, which run all day. But these are totals, so they cannot prove the cause.
          </li>
          <li>
            <strong>Everything about the weather.</strong> Only temperature is taken into account,
            not humidity, wind or sunshine.
          </li>
          <li>
            <strong>All of Virginia.</strong> Dominion&rsquo;s zone covers parts of Virginia and
            North Carolina.
          </li>
        </ul>
        <p className="note">
          How the comparison works: each day is matched with the 10 days of {first} closest in
          temperature, weekdays with weekdays. Tested on days of {first} it had not used, it was
          off by 3.6% on average.
        </p>
      </section>
    </>
  )
}

export default function DemandGrowth() {
  const { result, failed } = useResult('growth.json')
  return (
    <>
      <h1>How much has demand grown?</h1>
      {result ? <Growth result={result} /> : <Status failed={failed} />}
    </>
  )
}
