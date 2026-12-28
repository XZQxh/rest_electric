import { shift, dow, today } from '../stats.js'

// Opt-in, local-only UI test data. No Supabase calls, storage or writes.
export function fixture(end = today(), count = 440) {
  let balance = 12600
  const days = []
  let seed = 14221
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  for (let i = 0; i < count; i++) {
    const day = shift(end, i - count + 1),
      weekend = dow(day) >= 5,
      samples = [],
      flags = []
    const old = i < count - 65,
      gap = i === count - 18,
      flat = i === count - 10
    if (i === 0 || i === count - 1) flags.push('partial')
    if (gap) flags.push('gap')
    if (flat) flags.push('flat')
    if (i === count - 9) flags.push('after_flat')
    const scale = (0.56 + random() * 0.83) * (weekend ? 1.28 : 1) * (i === count - 9 ? 1.7 : 1)
    const recharge = balance < 3100 ? 10000 : 0
    const start = balance
    for (let h = old ? 8 : 0; h < (i === count - 1 ? 16 : 24); h += old ? 2 : 1) {
      if (gap && h < 13) continue
      if (h === 14) balance += recharge
      balance -= flat
        ? 0
        : Math.round((old ? 3 : 1) * scale * (h < 7 ? 9 : h > 17 ? 54 : 31) * (0.55 + random()))
      samples.push([
        day + 'T' + String(h).padStart(2, '0') + ':0' + Math.floor(random() * 10) + ':00+08:00',
        balance,
      ])
    }
    days.push({
      day,
      weekend,
      samples,
      flags,
      balance,
      recharge,
      estimated: recharge,
      correction: null,
      used: start + recharge - balance,
    })
  }
  return days
}
