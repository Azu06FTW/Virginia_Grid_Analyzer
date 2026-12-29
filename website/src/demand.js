const HOUR = 60 * 60 * 1000
const DAY = 24 * HOUR
const EASTERN = 'America/New_York'
export const MOST_HOURLY_DAYS = 31 // Longer periods show one point per day

const eastern = (options) => new Intl.DateTimeFormat('en-US', { timeZone: EASTERN, ...options })
const dayFormat = eastern({ month: 'short', day: 'numeric' })
const monthFormat = eastern({ month: 'short', year: 'numeric' })
const yearFormat = eastern({ month: 'short', day: 'numeric', year: 'numeric' })
const clockFormat = eastern({ hour: 'numeric' })
const timeFormat = eastern({ weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric' })
const fullFormat = eastern({ month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric' })
const shortFormat = eastern({ month: 'short', day: 'numeric', hour: 'numeric' })
const hourFormat = eastern({ hour: 'numeric', hourCycle: 'h23' })
const partsFormat = eastern({ year: 'numeric', month: '2-digit', day: '2-digit' })
const dateFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric',
})

export const formatDay = (time) => dayFormat.format(time)
export const formatShortTime = (time) => shortFormat.format(time)
export const formatFullTime = (time) => fullFormat.format(time)
export const formatTime = (time) => timeFormat.format(time)
export const formatDemand = (value) => `${Math.round(value).toLocaleString('en-US')} MWh`

// Each value is named after the end of its hour. These say it as "Jun 24, 2025" and "5 PM to 6 PM"
export const formatHourDate = (time) => yearFormat.format(time - HOUR)
export const formatHour = (time) =>
  `${clockFormat.format(time - HOUR)} to ${clockFormat.format(time)}`

// Days are written as '2026-12-26', which is also what a date box uses
export const formatDate = (date) => dateFormat.format(Date.parse(date))
export const addDays = (date, days) =>
  new Date(Date.parse(date) + days * DAY).toISOString().slice(0, 10)
export const countDays = (first, last) => (Date.parse(last) - Date.parse(first)) / DAY + 1

/** The moment a day starts in Eastern time, which is 4 or 5 hours behind UTC. */
export function startOfDay(date) {
  const guess = Date.parse(date) + 5 * HOUR
  return guess - Number(hourFormat.format(guess)) * HOUR
}

function easternDate(time) {
  const [month, day, year] = partsFormat.format(time).split('/')
  return `${year}-${month}-${day}`
}

/** The days a visitor can choose from. Each value is named after the end of its hour. */
export function findLimits(result) {
  const start = Date.parse(result.first_hour_utc)
  const end = start + (result.demand_mwh.length - 1) * HOUR
  const first = easternDate(start - HOUR)
  // The first day only counts if its first hour is there
  return {
    first: startOfDay(first) + HOUR < start ? addDays(first, 1) : first,
    last: easternDate(end - HOUR),
  }
}

/** One point per hour. A missing hour has no value, so the line breaks instead of guessing. */
export function pickHours(result, first, days) {
  const start = Date.parse(result.first_hour_utc)
  const points = []
  const end = startOfDay(addDays(first, days))
  for (let time = startOfDay(first) + HOUR; time <= end; time += HOUR) {
    const index = (time - start) / HOUR
    if (index >= 0 && index < result.demand_mwh.length) {
      points.push({ time, demand: result.demand_mwh[index] })
    }
  }
  return points
}

export function average(points) {
  const values = points.map((point) => point.demand).filter((value) => value !== null)
  return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null
}

/** One point per day, with the average hour. A day with missing hours has no value. */
export function toDays(points) {
  const days = new Map()
  let next = -Infinity
  let day
  for (const point of points) {
    if (point.time > next) {
      const date = easternDate(point.time - HOUR)
      next = startOfDay(addDays(date, 1))
      day = { date, time: startOfDay(date), hours: [] }
      days.set(date, day)
    }
    day.hours.push(point)
  }
  return [...days.values()].map(({ date, time, hours }) => {
    const known = hours.filter((point) => point.demand !== null)
    // A day has 23 hours when the clocks go forward
    return { date, time, demand: known.length >= 23 ? average(known) : null }
  })
}

export function findPeak(points) {
  return points.reduce((best, point) => (point.demand > (best?.demand ?? 0) ? point : best), null)
}

/** Marks for the time axis: hours, days or months, so that there are never more than about 8. */
export function makeTicks(first, days) {
  if (days <= 2) {
    const ticks = []
    const end = startOfDay(addDays(first, days))
    for (let time = startOfDay(first); time <= end; time += HOUR) {
      if (Number(hourFormat.format(time)) % (days * 6) === 0) ticks.push(time)
    }
    return { ticks, format: (time) => clockFormat.format(time) }
  }
  const dates = Array.from({ length: days }, (_, index) => addDays(first, index))
  if (days <= 200) {
    const step = Math.ceil(days / 7)
    return { ticks: dates.filter((_, i) => i % step === 0).map(startOfDay), format: formatDay }
  }
  const step = [1, 2, 3, 6, 12].find((months) => days / 30 / months <= 8) ?? 12
  const starts = dates.filter((date) => date.endsWith('-01') && (Number(date.slice(5, 7)) - 1) % step === 0)
  return { ticks: starts.map(startOfDay), format: (time) => monthFormat.format(time) }
}
