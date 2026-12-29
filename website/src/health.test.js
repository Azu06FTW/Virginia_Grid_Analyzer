import { expect, it } from 'vitest'
import { describeAge, formatShare, judge, nameDatasets } from './health.js'

const health = (test, check) => ({
  made_at: '2026-01-01T00:00:00+00:00',
  tests: [{ rule: 'A', ...test }],
  outside_checks: { checks: [{ name: 'B', passed: check }] },
})
const good = { passed: 2, total: 2 }
const at = (text) => Date.parse(text)

it('warns when the daily update has stopped, but not when it is only some hours late', () => {
  expect(judge(health(good, true), at('2026-01-02T20:00Z')).late).toBe(false)
  expect(judge(health(good, true), at('2026-01-03T01:00Z')).late).toBe(true)
})

it('notices a failed test and a failed outside check', () => {
  const now = at('2026-01-01T05:00Z')
  expect(judge(health(good, true), now)).toEqual({ age: '5 hours ago', late: false, allPassed: true })
  expect(judge(health({ passed: 1, total: 2 }, true), now).allPassed).toBe(false)
  expect(judge(health(good, false), now).allPassed).toBe(false)
})

it('never rounds up to 100%', () => {
  expect(formatShare(0.999986)).toBe('99.9%')
  expect(formatShare(1)).toBe('100.0%')
  expect(formatShare(0.29)).toBe('29.0%')
})

it('puts ages into words', () => {
  expect(describeAge(0.5)).toBe('less than an hour ago')
  expect(describeAge(1.9)).toBe('1 hour ago')
  expect(describeAge(75)).toBe('3 days ago')
})

it('names the sources, even one it does not know', () => {
  expect(nameDatasets(['alerts', 'new_one'])).toBe('weather alerts, new_one')
})
