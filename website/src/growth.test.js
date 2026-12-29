import { describe, expect, it } from 'vitest'
import {
  beyondWeather, describeChange, describeGap, formatChange, rankZones, toBars, toCsv,
} from './growth.js'

const zone = (area, average) => ({ area, average, is_zone: true })

it('ranks zones, leaving out the total and zones without enough data', () => {
  const areas = [
    zone('A', -0.1), zone('B', 0.3), zone('C', null), { area: 'PJM', average: 0.9, is_zone: false },
  ]
  expect(rankZones(areas, 'average').map((row) => row.area)).toEqual(['B', 'A'])
})

describe('toBars', () => {
  it('starts rises and ends falls at the same zero', () => {
    const [rise, fall] = toBars([zone('A', 0.3), zone('B', -0.1)], 'average')
    expect(rise.left).toBeCloseTo(25)
    expect(rise.width).toBeCloseTo(75)
    expect(fall.left).toBeCloseTo(0)
    expect(fall.width).toBeCloseTo(25)
  })

  it('handles zones that did not change', () => {
    expect(toBars([zone('A', 0)], 'average')[0].width).toBe(0)
  })
})

it('compares the last year with 2019 in the same weather', () => {
  const weather = [
    { year: 2019, actual_mwh: 100, expected_mwh: 100 },
    { year: 2025, actual_mwh: 120, expected_mwh: 80 },
  ]
  expect(beyondWeather(weather)).toBeCloseTo(0.5)
})

it('shows the direction of a change, and says when there is none to show', () => {
  expect(formatChange(0.3181)).toBe('+31.8%')
  expect(formatChange(-0.0712)).toBe('-7.1%')
  expect(formatChange(null)).toBe('Not enough data')
})

it('puts a change into words', () => {
  expect(describeChange(0.3181)).toBe('rose 31.8%')
  expect(describeChange(-0.0712)).toBe('fell 7.1%')
  expect(describeGap(0.336)).toBe('33.6% above')
  expect(describeGap(-0.02)).toBe('2.0% below')
})

it('writes CSV that survives commas, quotes and empty values', () => {
  expect(toCsv([{ name: 'A, "B"', value: null }], ['name', 'value'])).toBe('name,value\n"A, ""B""",')
})
