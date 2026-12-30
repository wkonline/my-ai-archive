import { describe, expect, it } from 'vitest'
import { CHART_COLORS, WHEEL_12_COLORS, WHEEL_24_COLORS, pickColors } from '../components/chartColors'

describe('chartColors', () => {
  it('keeps palettes at their documented sizes', () => {
    expect(CHART_COLORS).toHaveLength(10)
    expect(WHEEL_12_COLORS).toHaveLength(12)
    expect(WHEEL_24_COLORS).toHaveLength(24)
  })

  it('returns one color per requested item', () => {
    expect(pickColors(0)).toHaveLength(1)
    expect(pickColors(5)).toHaveLength(5)
    expect(pickColors(12)).toHaveLength(12)
  })
})
