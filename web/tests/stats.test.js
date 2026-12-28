import { test } from 'node:test'
import { hourly } from '../intervals.js'
import assert from 'node:assert/strict'
import {
  range,
  stamp,
  shift,
  dow,
  mean,
  fmt,
  median,
  groups,
  parseAmount,
  compare,
  rolling,
  monthChanges,
  csv,
  change,
} from '../stats.js'
const row = (day, used = 0, flags = [], readings = []) => ({
  day,
  used,
  flags,
  recharge: 0,
  estimated: 0,
  correction: null,
  balance: null,
  weekend: dow(day) > 4,
  samples: readings.map(([clock, value]) => [day + 'T' + clock + ':00+08:00', value]),
})
test('北京时间、闰日和跨年边界', () => {
  assert.equal(stamp('2024-02-28T16:02:03Z'), '2024-02-29 00:02:03')
  assert.deepEqual(range('上月', '2024-03-15'), ['2024-02-01', '2024-02-29'])
  assert.deepEqual(range('上月', '2026-01-12'), ['2025-12-01', '2025-12-31'])
  assert.deepEqual(range('近7天', '2026-01-02'), ['2025-12-27', '2026-01-02'])
})
test('按起点分小时，按实际总时长加权，保留零扣电并跳过充值', () => {
  const d = row(
    '2026-05-01',
    0,
    [],
    [
      ['08:01', 300],
      ['09:07', 190],
      ['10:07', 190],
      ['11:05', 600],
    ],
  )
  const r = hourly([d], false)
  assert.ok(Math.abs(r.slots[8].rate - 100) < 1e-9)
  assert.equal(r.slots[9].rate, 0)
  assert.equal(r.slots[10].rate, null)
  assert.equal(r.one.n, 2)
  assert.equal(r.one.rate, 110 / 2.1)
  assert.equal(r.skipped, 1)
})
test('旧两小时、整夜、长断档不会填补小时图', () => {
  const rows = [
    row(
      '2026-01-01',
      0,
      [],
      [
        ['20:05', 2100],
        ['22:05', 1900],
      ],
    ),
    row(
      '2026-01-02',
      0,
      [],
      [
        ['08:05', 900],
        ['15:03', 500],
      ],
    ),
  ]
  const r = hourly(rows, true)
  assert.equal(r.overnight.rate, 100)
  assert.equal(r.two.rate, 100)
  assert.equal(r.skipped, 1)
  assert.equal(r.coverage, 0)
})
test('跨午夜归起点，端点任一被标记时按口径排除', () => {
  const rows = [
    row('2026-01-02', 0, [], [['23:01', 200]]),
    row('2026-01-03', 0, ['partial'], [['00:01', 180]]),
  ]
  assert.equal(hourly(rows, true).one.n, 0)
  const r = hourly(rows, false)
  assert.equal(r.grid[4][23].rate, 20)
  assert.equal(r.grid[4][23].flag, true)
  assert.equal(r.types[1][23].n, 0)
})
test('仅 21 时有小时样本时，保留原时段分布，不报告单点峰谷', () => {
  const rows = [
    row('2026-12-25', 0, [], [['08:07', 1600], ['10:17', 1470], ['12:07', 1360], ['22:07', 1100]]),
    row('2026-12-26', 0, [], [['08:07', 900], ['10:07', 780], ['21:07', 600], ['22:07', 560]]),
    row('2026-12-27', 0, ['partial', 'gap'], [['00:07', 490], ['01:07', 470], ['02:07', 440]]),
  ]
  const r = hourly(rows, true)
  assert.equal(r.coverage, 1)
  assert.equal(r.slots[21].n, 1)
  assert.equal(r.peak, null)
  assert.equal(r.low, null)
  assert.equal(r.two.n, 3)
  assert.equal(r.overnight.n, 1)
  assert.equal(r.excluded.one, 2)
  assert.equal(r.excluded.flagged, 3)
  assert.equal(r.bands.find(b => b.label === '08–10').n, 2)
  assert.ok(Math.abs(r.bands.find(b => b.label === '08–10').rate - 60) < 1e-8)
  assert.equal(r.bands.find(b => b.label === '22–次日08').rate, 20)
  assert.equal(r.slots[8].rate, null)
  assert.equal(hourly(rows, false).coverage, 3)
})
test('区间统计分开计数，不补齐缺失小时，真实零扣电可见', () => {
  const r = hourly([row('2026-12-01', 0, [], [
    ['08:07', 200], ['10:07', 200], ['12:07', 250], ['17:07', 210], ['19:07', 180],
  ])], true)
  assert.deepEqual(r.bands.map(b => [b.label, b.rate]), [['08–10', 0], ['17–19', 15]])
  assert.equal(r.excluded.rise, 1)
  assert.equal(r.excluded.irregular, 1)
  assert.equal(r.skipped, 2)
  assert.equal(r.coverage, 0)
})
test('只从至少有 3 段读数的不同小时比较峰谷', () => {
  const rows = [1,2,3].map(i => row('2026-12-0' + i, 0, [], [
    ['08:07', 500], ['09:07', 480], ['10:07', 450], ...(i===1 ? [['11:07', 50]] : []),
  ]))
  const r = hourly(rows, true)
  assert.equal(r.peak.h, 9)
  assert.equal(r.low.h, 8)
  assert.equal(r.one.n, 7)
})
test('对账保留标记日，统计仅使用有效样本', () => {
  const rows = [row('2026-01-02', 100), row('2026-01-03', 500, ['after_flat']), row('2026-01-04', 0)]
  rows[1].recharge = 1200
  assert.deepEqual(groups(rows, '周', true), [
    { day: '2025-12-29', n: 3, used: 600, recharge: 1200, avg: 50 },
  ])
  assert.equal(compare(rows)[1].median, 250)
  assert.equal(mean([]), null)
  assert.equal(median([]), null)
  assert.equal(change(1, 0), null)
  assert.equal(fmt(0), '0.00')
  assert.equal(fmt(null), '—')
})
test('均线使用所选区间前的历史，缺少整日时保持空值', () => {
  const rows = Array.from({ length: 8 }, (_, i) =>
    row(shift('2026-01-01', i), i * 100, i === 7 ? ['gap'] : []),
  )
  assert.deepEqual(rolling(rows, rows.slice(-2), true), [300, 350])
  assert.deepEqual(rolling(rows.slice(2), rows.slice(-2), false), [null, null])
})
test('只以完整自然月计算同比和环比', () => {
  const rows = Array.from({ length: 397 }, (_, i) => row(shift('2025-01-01', i), i >= 365 ? 200 : 100))
  assert.deepEqual(monthChanges(rows), { day: '2026-01', mom: 100, yoy: 100 })
})
test('充值校正按分校验，校正后用电不允许为负', () => {
  const d = { used: 90, recharge: 100 }
  assert.equal(parseAmount('0.10', d), 10)
  for (const s of ['0.09', '-1', '1.234', '1e3', '', '10000000']) assert.equal(parseAmount(s, d), null)
  assert.equal(parseAmount('0', { ...d, used: 100 }), 0)
})
test('CSV 保留中文、零值及缺测值', () => {
  const out = csv([row('2026-01-01', 0, ['flat'])], false)
  assert.match(out, /"0.00","—"/)
  assert.ok(out.includes('零扣电'))
})
