export const labels = { partial: '非完整日', gap: '采样不足', flat: '零扣电', after_flat: '零扣电次日' }
export const weeks = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
export const periods = ['近7天', '近30天', '本月', '上月', '本年', '全部', '自定义']
export const fmt = (v, digits = 2) => (v == null ? '—' : (v / 100).toFixed(digits))
export const sum = (rows, key) => rows.reduce((n, d) => n + d[key], 0)
export const mean = (rows) => (rows.length ? sum(rows, 'used') / rows.length : null)
export function median(rows) {
  const a = rows.map((d) => d.used).sort((a, b) => a - b)
  const i = Math.floor(a.length / 2)
  return !a.length ? null : a.length % 2 ? a[i] : (a[i - 1] + a[i]) / 2
}
export const change = (n, base) => (n == null || !base ? null : (n / base - 1) * 100)
export const percent = (n) => (n == null ? '—' : (n > 0 ? '+' : '') + n.toFixed(1) + '%')
const dateFormat = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})
export const stamp = (t) => dateFormat.format(new Date(t))
export const today = () => stamp(Date.now()).slice(0, 10)
export const shift = (day, n) => new Date(Date.parse(day) + n * 86400000).toISOString().slice(0, 10)
export const diff = (a, b) => Math.round((Date.parse(a) - Date.parse(b)) / 86400000)
export const dow = (day) => (new Date(day).getUTCDay() + 6) % 7
export const monthStart = (day) => day.slice(0, 7) + '-01'
export function range(period, now, first, custom) {
  const month = monthStart(now),
    last = shift(month, -1)
  switch (period) {
    case '本月':
      return [month, now]
    case '上月':
      return [monthStart(last), last]
    case '本年':
      return [now.slice(0, 4) + '-01-01', now]
    case '全部':
      return [first || now, now]
    case '自定义':
      return custom
    default:
      return [shift(now, period === '近7天' ? -6 : -29), now]
  }
}
export const between = (rows, [start, end]) => rows.filter((d) => d.day >= start && d.day <= end)
export const eligible = (rows, clean) => (clean ? rows.filter((d) => !d.flags.length) : rows)
export function rolling(all, rows, clean) {
  const index = new Map(all.map((d) => [d.day, d]))
  return rows.map((d) => {
    const win = Array.from({ length: 7 }, (_, i) => index.get(shift(d.day, -i)))
    return win.every(Boolean) ? mean(eligible(win, clean)) : null
  })
}
export function groups(rows, unit, clean) {
  const buckets = new Map()
  for (const row of rows) {
    const key =
      unit === '月' ? row.day.slice(0, 7) : unit === '周' ? shift(row.day, -dow(row.day)) : row.day
    if (!buckets.has(key)) buckets.set(key, [])
    buckets.get(key).push(row)
  }
  return Array.from(buckets, ([day, items]) => ({
    day,
    used: sum(items, 'used'),
    recharge: sum(items, 'recharge'),
    avg: mean(eligible(items, clean)),
    n: items.length,
  }))
}
export function monthChanges(rows) {
  // Compare only complete calendar months, never a partial month to a full one.
  const complete = groups(rows, '月', false).filter(
    (m) => new Date(Date.UTC(+m.day.slice(0, 4), +m.day.slice(5), 0)).getUTCDate() === m.n,
  )
  const last = complete.at(-1)
  if (!last) return null
  const previous = (key) => change(last.used, complete.find((m) => m.day === key)?.used)
  return {
    day: last.day,
    mom: previous(shift(last.day + '-01', -1).slice(0, 7)),
    yoy: previous(+last.day.slice(0, 4) - 1 + last.day.slice(4)),
  }
}
export const compare = (rows) =>
  [false, true].map((weekend) => {
    const list = rows.filter((d) => d.weekend === weekend)
    return { name: weekend ? '周末' : '周中', avg: mean(list), median: median(list), n: list.length }
  })

export function parseAmount(value, d) {
  const s = String(value).trim()
  const cents = Math.round(Number(s) * 100)
  return /^\d{1,7}(\.\d{1,2})?$/.test(s) && cents + d.used >= d.recharge ? cents : null
}
export function csv(rows, raw) {
  const data = raw
    ? [
        ['北京时间', '余额（度）', '日期标记'],
        ...rows.map((x) => [x.time, fmt(x.balance), x.flags.map((f) => labels[f] || f).join('、')]),
      ]
    : [
        [
          '日期',
          '用电（度）',
          '期末余额（度）',
          '充值（元）',
          '推算（元）',
          '人工校正（元）',
          '样本数',
          '日期标记',
        ],
        ...rows.map((d) => [
          d.day,
          fmt(d.used),
          fmt(d.balance),
          fmt(d.recharge),
          fmt(d.estimated),
          fmt(d.correction),
          d.samples.length,
          d.flags.map((f) => labels[f] || f).join('、'),
        ]),
      ]
  return (
    '\uFEFF' +
    data.map((r) => r.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(',')).join('\r\n')
  )
}
