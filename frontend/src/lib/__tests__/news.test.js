import { describe, expect, it } from 'vitest'
import { dayLabel, groupByDay, relativeTime } from '../news'

const now = new Date(2026, 11, 4, 12, 0).getTime()
const at = (d, h, m = 0) => new Date(2026, 11, d, h, m).toISOString()

describe('news helpers', () => {
  it('relative time', () => {
    expect(relativeTime(at(4, 11, 59, 30), now)).toBe('1 min ago')
    expect(relativeTime(at(4, 11, 48), now)).toBe('12 min ago')
    expect(relativeTime(at(4, 9, 30), now)).toBe('2 h ago')
    expect(relativeTime(at(1, 12), now)).toBe('3 d ago')
    expect(relativeTime(at(4, 12, 5), now)).toBe('just now')   // a clock slightly ahead
  })

  it('day labels', () => {
    expect(dayLabel(at(4, 0, 5), now)).toBe('TODAY')
    expect(dayLabel(at(3, 23, 55), now)).toBe('YESTERDAY')
    expect(dayLabel(at(1, 9), now)).toBe('TUE 1 DEC')
  })

  it('groups consecutive days', () => {
    const groups = groupByDay([{ published_at: at(4, 10) }, { published_at: at(4, 8) }, { published_at: at(3, 22) }], now)
    expect(groups.map(g => [g.label, g.items.length])).toEqual([['TODAY', 2], ['YESTERDAY', 1]])
  })
})
