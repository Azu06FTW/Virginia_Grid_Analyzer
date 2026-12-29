const HOUR = 60 * 60 * 1000
const LATE_AFTER = 48 // Hours. The update runs daily, but GitHub can start it many hours late

const DATASETS = {
  pjm_region: 'PJM totals',
  pjm_fuel: 'generation by fuel',
  pjm_zones: 'zone demand',
  temperature: 'temperatures',
  temperature_day_ahead: 'temperature forecasts',
  alerts: 'weather alerts',
}

export const nameDatasets = (names) => names.map((name) => DATASETS[name] ?? name).join(', ')

/** Rounded down, so that 99.99% never looks like a perfect 100%. */
export function formatShare(share) {
  return `${(Math.floor(share * 1000 + 1e-9) / 10).toFixed(1)}%`
}

export function describeAge(hours) {
  if (hours < 1) return 'less than an hour ago'
  const [count, unit] = hours < 48 ? [Math.floor(hours), 'hour'] : [Math.floor(hours / 24), 'day']
  return `${count} ${unit}${count === 1 ? '' : 's'} ago`
}

/**
 * A failed check stops the update, so this page cannot report it. What a visitor can see is that
 * the page has become old. That is why its age is worked out in the browser.
 */
export function judge(health, now) {
  const hours = Math.max(0, (now - Date.parse(health.made_at)) / HOUR)
  const checks = [
    ...health.tests.map((test) => test.passed === test.total),
    ...health.outside_checks.checks.map((check) => check.passed),
  ]
  return { age: describeAge(hours), late: hours > LATE_AFTER, allPassed: checks.every(Boolean) }
}
