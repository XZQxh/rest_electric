import { weeks, stamp, diff, dow } from './stats.js'

function bucket() {
  return { n: 0, hours: 0, drop: 0, rate: null, flag: false }
}
function record(item, drop, hours, flag) {
  item.flag ||= flag
  item.n++
  item.hours += hours
  item.drop += drop
  item.rate = item.drop / item.hours
}
const series = () => Array.from({ length: 24 }, bucket)
const pad = h => String(h).padStart(2, '0')

// Use both the clock boundaries and the elapsed time to allow timer jitter.
// Never split a multi-hour reading into synthetic hourly observations.
function duration(start, end, hours) {
  const span = diff(end.day, start.day) * 24 + end.h - start.h
  if (span === 1 && hours >= 0.75 && hours <= 1.25) return 'one'
  if (span === 2 && hours >= 1.75 && hours <= 2.25) return 'two'
  if (span === 10 && start.h === 22 && end.h === 8 && hours >= 9 && hours <= 11) return 'overnight'
  return null
}

export function hourly(rows, clean) {
  const grid = weeks.map(series)
  const slots = series()
  const types = [series(), series()]
  const day = bucket(), night = bucket()
  const totals = { one: bucket(), two: bucket(), overnight: bucket() }
  const excluded = { irregular: 0, rise: 0, flagged: 0, one: 0 }
  const bands = new Map()
  let prev
  for (const row of rows) {
    for (const [time, balance] of row.samples) {
      const p = prev
      prev = {
        time: Date.parse(time),
        balance,
        h: +stamp(time).slice(11, 13),
        day: row.day,
        flag: !!row.flags.length,
      }
      if (!p) continue
      const hours = (prev.time - p.time) / 3600000
      const kind = duration(p, prev, hours)
      if (!kind || p.balance == null || balance == null) {
        excluded.irregular++
        continue
      }
      const drop = p.balance - balance
      if (drop < 0) {
        excluded.rise++
        continue
      }
      const flag = p.flag || prev.flag
      if (flag && clean) {
        excluded.flagged++
        if (kind === 'one') excluded.one++
        continue
      }
      record(totals[kind], drop, hours, flag)
      const h = p.h
      if (kind === 'one') {
        const k = dow(p.day)
        for (const b of [slots[h], types[+(k >= 5)][h], grid[k][h], h >= 8 && h < 22 ? day : night])
          record(b, drop, hours, flag)
      } else {
        const label = pad(h) + '–' + (p.day === prev.day ? '' : '次日') + pad(prev.h)
        if (!bands.has(label)) bands.set(label, { ...bucket(), label, h, kind })
        record(bands.get(label), drop, hours, flag)
      }
    }
  }
  const ranked = slots
    .map((b, h) => ({ ...b, h }))
    .filter(b => b.n >= 3)
    .sort((a, b) => a.rate - b.rate)
  const distinct = ranked.length > 1 && ranked[0].rate < ranked.at(-1).rate
  return {
    ...totals, grid, slots, types, day, night, excluded,
    bands: [...bands.values()].sort((a, b) => a.h - b.h || a.hours / a.n - b.hours / b.n),
    skipped: excluded.flagged + excluded.irregular + excluded.rise,
    peak: distinct ? ranked.at(-1) : null,
    low: distinct ? ranked[0] : null,
    coverage: slots.filter(b => b.n).length,
  }
}
