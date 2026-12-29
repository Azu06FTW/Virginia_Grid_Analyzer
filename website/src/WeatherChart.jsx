import {
  CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { formatDemand } from './demand.js'
import { formatChange } from './growth.js'

const LINES = [
  { key: 'expected_mwh', label: 'Estimate: 2019 habits, same weather', color: 'var(--context)' },
  { key: 'actual_mwh', label: 'Really used', color: 'var(--series-1)' },
]
const STEP = 4000

function WeatherTooltip({ active, payload }) {
  const row = payload?.[0]?.payload
  if (!active || !row) return null
  return (
    <div className="tooltip">
      <strong>{row.year}</strong>
      <span>Really used: {formatDemand(row.actual_mwh)}</span>
      <span>Estimate with 2019 habits: {formatDemand(row.expected_mwh)}</span>
      <span>Difference: {formatChange(row.actual_mwh / row.expected_mwh - 1)}</span>
    </div>
  )
}

export default function WeatherChart({ rows }) {
  const highest = Math.max(...rows.flatMap((row) => [row.actual_mwh, row.expected_mwh]))
  const ticks = [0]
  while (ticks.at(-1) < highest) ticks.push(ticks.at(-1) + STEP)

  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 24, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" />
          <XAxis
            dataKey="year" type="number" domain={['dataMin', 'dataMax']} tickLine={false}
            ticks={rows.map((row) => row.year)} padding={{ left: 8, right: 8 }}
            stroke="var(--axis)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
          />
          <YAxis
            domain={[0, ticks.at(-1)]} ticks={ticks} tickFormatter={(value) => (value ? `${value / 1000}K` : '0')}
            axisLine={false} tickLine={false} width={40}
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
          />
          <Tooltip content={<WeatherTooltip />} cursor={{ stroke: 'var(--axis)' }} />
          {LINES.map(({ key, label, color }) => (
            <Line
              key={key} dataKey={key} type="linear" stroke={color} strokeWidth={2}
              dot={{ r: 4, fill: color, stroke: 'var(--surface)', strokeWidth: 2 }}
              activeDot={{ r: 5, fill: color, stroke: 'var(--surface)', strokeWidth: 2 }}
              isAnimationActive={false}
            >
              <LabelList
                dataKey={key}
                content={({ x, y, index }) => index === rows.length - 1 && (
                  <text className="line-label" x={x + 8} y={y + (key === 'actual_mwh' ? -12 : 22)}
                    textAnchor="end">
                    {label}
                  </text>
                )}
              />
            </Line>
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
