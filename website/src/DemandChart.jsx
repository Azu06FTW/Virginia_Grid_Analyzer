import {
  CartesianGrid, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { findPeak, formatDate, formatDemand, formatTime, makeTicks, startOfDay } from './demand.js'

const STEP = 2000

function DemandTooltip({ active, payload }) {
  const point = payload?.[0]?.payload
  if (!active || !point) return null
  return (
    <div className="tooltip">
      <strong>{formatDemand(point.demand)}</strong>
      <span>{point.date ? `Average on ${formatDate(point.date)}` : `Hour ending ${formatTime(point.time)}`}</span>
    </div>
  )
}

export default function DemandChart({ points, first, days, isHourly }) {
  const peak = findPeak(points)
  const values = points.map((point) => point.demand).filter((value) => value !== null)
  const low = Math.floor(Math.min(...values) / STEP) * STEP
  const high = Math.ceil((peak.demand + STEP / 2) / STEP) * STEP
  const ticks = []
  for (let value = low; value <= high; value += STEP) ticks.push(value)
  const times = makeTicks(first, days)
  const start = startOfDay(first)
  const middle = (start + points.at(-1).time) / 2
  const anchor = peak.time > middle ? 'end' : 'start'

  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" />
          <XAxis
            dataKey="time" type="number" scale="time" domain={[start, 'dataMax']}
            ticks={times.ticks} tickFormatter={times.format} tickLine={false} minTickGap={12}
            stroke="var(--axis)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
          />
          <YAxis
            domain={[low, high]} ticks={ticks} tickFormatter={(value) => `${value / 1000}K`}
            axisLine={false} tickLine={false} width={40}
            tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
          />
          <Tooltip content={<DemandTooltip />} cursor={{ stroke: 'var(--axis)' }} />
          <Line
            dataKey="demand" type="linear" stroke="var(--series-1)" strokeWidth={2}
            strokeLinecap="round" strokeLinejoin="round" dot={false} isAnimationActive={false}
            activeDot={{ r: 5, fill: 'var(--series-1)', stroke: 'var(--surface)', strokeWidth: 2 }}
          />
          <ReferenceDot
            x={peak.time} y={peak.demand} r={5}
            fill="var(--series-1)" stroke="var(--surface)" strokeWidth={2}
            label={({ viewBox }) => (
              <text
                className="peak-label" textAnchor={anchor}
                x={viewBox.x + viewBox.width / 2} y={viewBox.y - 8}
              >
                {isHourly ? 'Highest' : 'Highest daily average'}: {formatDemand(peak.demand)}
              </text>
            )}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
