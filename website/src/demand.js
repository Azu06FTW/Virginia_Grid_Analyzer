const HOUR = 60 * 60 * 1000
const EASTERN = 'America/New_York'

const dayFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: EASTERN, month: 'short', day: 'numeric',
})
const timeFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: EASTERN, weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric',
})
const shortFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: EASTERN, month: 'short', day: 'numeric', hour: 'numeric',
})
const hourFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: EASTERN, hour: 'numeric', hourCycle: 'h23',
})

export const formatDay = (time) => dayFormat.format(time)
export const formatShortTime = (time) => shortFormat.format(time)
export const formatTime = (time) => timeFormat.format(time)
export const formatDemand = (value) => `${value.toLocaleString('en-US')} MWh`

/** One point per hour. A missing hour gets no value, so the line breaks instead of guessing. */
export function toPoints(rows) {
  if (!rows.length) return []
  const values = new Map(rows.map((row) => [Date.parse(row.hour_utc), row.demand_mwh]))
  const times = [...values.keys()]
  const last = Math.max(...times)
  const points = []
  for (let time = Math.min(...times); time <= last; time += HOUR) {
    points.push({ time, demand: values.get(time) ?? null })
  }
  return points
}

export function findPeak(points) {
  return points.reduce((best, point) => (point.demand > (best?.demand ?? 0) ? point : best), null)
}

/** Every second midnight in Eastern time, so the labels do not crowd each other. */
export function dayTicks(points, step = 2) {
  return points
    .filter((point) => Number(hourFormat.format(point.time)) === 0)
    .map((point) => point.time)
    .filter((_, index) => index % step === 0)
}
