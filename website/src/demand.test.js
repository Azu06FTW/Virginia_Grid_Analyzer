import { describe, expect, it } from 'vitest'
import {
  addDays, countDays, findLimits, findPeak, formatHour, formatHourDate, formatTime, makeTicks, pickHours, startOfDay, toDays,
} from './demand.js'

const iso = (time) => new Date(time).toISOString().slice(0, 13)
/** Hours from the first one on, each with its position as the value. */
const make = (first_hour_utc, length) => ({
  first_hour_utc, demand_mwh: Array.from({ length }, (_, index) => index + 1),
})

it('shows times in Eastern, in winter and in summer', () => {
  expect(formatTime(Date.parse('2026-12-26T05:00Z'))).toContain('12 AM')
  expect(formatTime(Date.parse('2026-07-01T04:00Z'))).toContain('12 AM')
})

it('names an hour by its start and end, and midnight belongs to the day before', () => {
  const lastHour = Date.parse('2025-06-25T04:00Z')
  expect(formatHourDate(lastHour)).toBe('Jun 24, 2025')
  expect(formatHour(lastHour).replaceAll('\u202f', ' ')).toBe('11 PM to 12 AM')
})

it('finds the start of a day, also when the clocks change', () => {
  const days = ['2026-01-15', '2026-07-01', '2026-03-08', '2026-03-09', '2026-11-01', '2026-11-02']
  expect(days.map((day) => iso(startOfDay(day)))).toEqual([
    '2026-01-15T05', '2026-07-01T04', '2026-03-08T05', '2026-03-09T04', '2026-11-01T04',
    '2026-11-02T05',
  ])
})

it('counts days across months and leap years', () => {
  expect(addDays('2024-02-28', 2)).toBe('2024-03-01')
  expect(countDays('2024-02-28', '2024-03-01')).toBe(3)
})

it('offers only days that the data covers', () => {
  // Midnight UTC is still the evening before in Virginia, so that day is not complete
  expect(findLimits(make('2019-01-01T00:00Z', 6 + 48))).toEqual({
    first: '2019-01-01', last: '2019-01-02',
  })
  expect(findLimits(make('2019-01-01T06:00Z', 24))).toEqual({
    first: '2019-01-01', last: '2019-01-01',
  })
})

describe('pickHours', () => {
  const winter = make('2026-01-01T06:00Z', 72)

  it('starts with the hour that ends at 1 a.m. and ends at midnight', () => {
    const points = pickHours(winter, '2026-01-02', 1)
    expect(points.map((point) => point.demand)).toEqual(winter.demand_mwh.slice(24, 48))
    expect(iso(points[0].time)).toBe('2026-01-02T06')
    expect(iso(points.at(-1).time)).toBe('2026-01-03T05')
  })

  it('stops where the data stops', () => {
    expect(pickHours(winter, '2026-01-03', 30)).toHaveLength(24)
  })

  it('knows that days have 23 or 25 hours when the clocks change', () => {
    expect(pickHours(make('2026-03-01T06:00Z', 400), '2026-03-08', 1)).toHaveLength(23)
    expect(pickHours(make('2026-10-28T05:00Z', 400), '2026-11-01', 1)).toHaveLength(25)
  })
})

it('averages each day, and leaves out a day with missing hours', () => {
  const result = make('2026-01-01T06:00Z', 72)
  result.demand_mwh.fill(100, 0, 24).fill(null, 24, 27).fill(300, 48, 72)
  expect(toDays(pickHours(result, '2026-01-01', 3))).toEqual([
    { date: '2026-01-01', time: startOfDay('2026-01-01'), demand: 100 },
    { date: '2026-01-02', time: startOfDay('2026-01-02'), demand: null },
    { date: '2026-01-03', time: startOfDay('2026-01-03'), demand: 300 },
  ])
})

it('finds the highest point and ignores gaps', () => {
  expect(findPeak([{ demand: 100 }, { demand: null }, { demand: 120 }]).demand).toBe(120)
  expect(findPeak([{ demand: null }])).toBe(null)
})

it('marks hours, days or months, but never too many', () => {
  expect(makeTicks('2026-01-02', 1).ticks.map(iso)).toEqual([
    '2026-01-02T05', '2026-01-02T11', '2026-01-02T17', '2026-01-02T23', '2026-01-03T05',
  ])
  for (const days of [1, 2, 3, 14, 31, 200, 201, 365, 1000, 2900]) {
    const { ticks } = makeTicks('2019-01-01', days)
    expect(ticks.length).toBeGreaterThan(2)
    expect(ticks.length).toBeLessThanOrEqual(9)
  }
})
