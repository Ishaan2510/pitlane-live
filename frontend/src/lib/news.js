// Display helpers for /api/news headlines (times are the reader's local time)

const MIN = 60e3, HOUR = 60 * MIN, DAY = 24 * HOUR

// "just now", "12 min ago", "2 h ago", "3 d ago"
export function relativeTime(iso, now = Date.now()) {
  const ms = Math.max(0, now - new Date(iso).getTime())
  if (ms < MIN) return 'just now'
  if (ms < HOUR) return `${Math.floor(ms / MIN)} min ago`
  if (ms < DAY) return `${Math.floor(ms / HOUR)} h ago`
  return `${Math.floor(ms / DAY)} d ago`
}

function dayStart(t) {
  const d = new Date(t)
  d.setHours(0, 0, 0, 0)
  return d.getTime()
}

// TODAY, YESTERDAY, then "TUE 1 DEC"
export function dayLabel(iso, now = Date.now()) {
  const days = Math.round((dayStart(now) - dayStart(iso)) / DAY)
  if (days <= 0) return 'TODAY'
  if (days === 1) return 'YESTERDAY'
  return new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
    .replace(',', '').toUpperCase()
}

// [{ label, items }] in the items' order (newest first)
export function groupByDay(items, now = Date.now()) {
  const groups = []
  for (const item of items) {
    const label = dayLabel(item.published_at, now)
    if (groups.at(-1)?.label !== label) groups.push({ label, items: [] })
    groups.at(-1).items.push(item)
  }
  return groups
}

export function clockTime(iso) {
  return new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
}
