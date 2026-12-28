import { describe, expect, it } from 'vitest'
import { dayTicks, findPeak, formatTime, toPoints } from './demand.js'

const row = (hour_utc, demand_mwh) => ({ hour_utc, demand_mwh })

describe('toPoints', () => {
  it('leaves a gap for a missing hour', () => {
    const points = toPoints([row('2026-12-26T01:00Z', 100), row('2026-12-26T03:00Z', 120)])
    expect(points.map((point) => point.demand)).toEqual([100, null, 120])
  })

  it('handles an empty file', () => {
    expect(toPoints([])).toEqual([])
  })
})

it('finds the highest hour and ignores gaps', () => {
  const points = toPoints([
    row('2026-12-26T01:00Z', 100), row('2026-12-26T03:00Z', 120), row('2026-12-26T04:00Z', 90),
  ])
  expect(findPeak(points).demand).toBe(120)
})

it('shows times in Eastern, in winter and in summer', () => {
  expect(formatTime(Date.parse('2026-12-26T05:00Z'))).toContain('12 AM')
  expect(formatTime(Date.parse('2026-07-01T04:00Z'))).toContain('12 AM')
})

it('puts day marks at Eastern midnight, also when the clocks change', () => {
  const rows = Array.from({ length: 96 }, (_, hour) =>
    row(new Date(Date.UTC(2026, 9, 31, hour)).toISOString(), 1))
  const ticks = dayTicks(toPoints(rows), 1).map((time) => new Date(time).toISOString().slice(0, 13))
  expect(ticks).toEqual(['2026-10-31T04', '2026-11-01T04', '2026-11-02T05', '2026-11-03T05'])
})
