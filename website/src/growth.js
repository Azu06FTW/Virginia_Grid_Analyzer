export const MEASURES = {
  average: 'Average',
  peak: 'Highest hour',
  base_load: 'Base load',
  overnight: 'Overnight',
}

const percent = new Intl.NumberFormat('en-US', {
  style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero',
})

export const formatChange = (value) => (value === null ? 'Not enough data' : percent.format(value))

/** The same change as words: "rose 31.8%" or "fell 7.1%". */
export function describeChange(value) {
  return `${value < 0 ? 'fell' : 'rose'} ${percent.format(Math.abs(value)).replace('+', '')}`
}

/** The same change as a distance: "33.6% above" or "2.0% below". */
export function describeGap(value) {
  return `${percent.format(Math.abs(value)).replace('+', '')} ${value < 0 ? 'below' : 'above'}`
}

/** The zones that can be compared, largest rise first. */
export function rankZones(areas, measure) {
  return areas
    .filter((area) => area.is_zone && area[measure] !== null)
    .toSorted((a, b) => b[measure] - a[measure])
}

/** Where each bar starts and how wide it is, in percent of the space. All bars share one zero. */
export function toBars(rows, measure) {
  const values = rows.map((row) => row[measure])
  const low = Math.min(0, ...values)
  const range = Math.max(0, ...values) - low || 1
  return rows.map((row) => ({
    ...row,
    left: ((Math.min(0, row[measure]) - low) / range) * 100,
    width: (Math.abs(row[measure]) / range) * 100,
  }))
}

/** How much higher the last year was than 2019 would have been in the same weather. */
export function beyondWeather(weather) {
  const last = weather.at(-1)
  return last.actual_mwh / last.expected_mwh - 1
}

export function toCsv(rows, columns) {
  const cell = (value) => {
    const text = String(value ?? '')
    return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
  }
  return [columns, ...rows.map((row) => columns.map((column) => row[column]))]
    .map((line) => line.map(cell).join(','))
    .join('\n')
}
