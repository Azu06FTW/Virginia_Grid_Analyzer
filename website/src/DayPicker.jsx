import { addDays, countDays } from './demand.js'

const SHORTCUTS = [
  { days: 7, label: 'Last 7 days' },
  { days: 14, label: 'Last 14 days' },
  { days: 30, label: 'Last 30 days' },
  { days: 365, label: 'Last 365 days' },
]

/** Any first day and any number of days. The choice is { first, days, typed }. */
export default function DayPicker({ limits, choice, onChange }) {
  const all = countDays(limits.first, limits.last)

  function changeFirst(first) {
    // While a date is being typed, it can be empty or outside the data for a moment
    if (first >= limits.first && first <= limits.last) onChange({ ...choice, first })
  }

  function changeDays(typed) {
    const days = Number(typed)
    const valid = Number.isInteger(days) && days >= 1
    onChange({ ...choice, typed, days: valid ? Math.min(days, all) : choice.days })
  }

  /** When the visitor leaves the box, show the number of days that is really used. */
  function finishDays() {
    const days = Math.min(choice.days, countDays(choice.first, limits.last))
    onChange({ ...choice, days, typed: String(days) })
  }

  const showLast = (days) =>
    onChange({ first: addDays(limits.last, 1 - days), days, typed: String(days) })

  return (
    <>
      <div className="filters">
        <label>
          First day
          <input
            type="date" value={choice.first} min={limits.first} max={limits.last} required
            onChange={(event) => changeFirst(event.target.value)}
          />
        </label>
        <label>
          How many days
          <input
            type="number" inputMode="numeric" min="1" max={all} step="1" value={choice.typed}
            onChange={(event) => changeDays(event.target.value)}
            onBlur={finishDays}
          />
        </label>
      </div>
      <div className="shortcuts">
        {SHORTCUTS.filter(({ days }) => days <= all).map(({ days, label }) => (
          <button key={days} type="button" onClick={() => showLast(days)}>{label}</button>
        ))}
        <button type="button" onClick={() => showLast(all)}>All days</button>
      </div>
    </>
  )
}
