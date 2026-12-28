<script setup>
import { computed } from 'vue'
import {
  BatteryCharging,
  Zap,
  ChartColumn,
  Wallet,
  ArrowUpRight,
  ArrowRight,
  CalendarRange,
  BriefcaseBusiness,
  Coffee,
  Plus,
  Info,
} from '@lucide/vue'
import {
  sum,
  fmt,
  mean,
  compare,
  rolling,
  change,
  percent,
  eligible,
  shift,
  between,
  labels,
} from './stats.js'
import { daily, line, dot, teal, orange, rose, blue, shared } from './metrics.js'
import Plot from './Plot.vue'
const p = defineProps(shared)
defineEmits(['go'])
const recent = computed(() => p.days.filter((d) => d.recharge > 0).reverse())
const remaining = computed(() => {
  if (p.latest?.balance == null) return null
  const date = p.latest.day
  const rate = mean(eligible(between(p.all, [shift(date, -7), shift(date, -1)]), p.clean))
  return rate > 0 ? Math.max(0, p.latest.balance / rate).toFixed(1) : null
})
const comparison = computed(() => compare(p.valid))
const difference = computed(() => change(comparison.value[1].avg, comparison.value[0].avg))
const x = computed(() => p.days.map((d) => d.day))
const details = computed(() => p.days.map((d) => d.flags.map((f) => labels[f] || f).join(' · ')))
const consumption = computed(() => [
  daily(
    '每日用电',
    p.days.map((d) => d.used),
  ),
  line('7 日均线', rolling(p.all, p.days, p.clean), orange),
  dot(
    '标记日',
    p.days.map((d) => (d.flags.length ? d.used : null)),
    rose,
  ),
])
const balance = computed(() => [
  line(
    '日末余额',
    p.days.map((d) => d.balance),
    blue,
    { area: true },
  ),
  dot(
    '充值日',
    p.days.map((d) => (d.recharge > 0 ? d.balance : null)),
    teal,
  ),
])
</script>
<template>
  <div class="stack">
    <div class="kpis">
      <article class="metric hero">
        <div>当前剩余电量<BatteryCharging /></div>
        <strong>{{ fmt(latest?.balance) }}<em>度</em></strong>
        <small title="按最新采样日前 7 天的有效日均用电估算">{{
          remaining == null ? '近 7 天样本不足' : '预计可用 ' + remaining + ' 天'
        }}</small>
      </article>
      <article class="metric">
        <div>累计用电<Zap /></div>
        <strong>{{ fmt(sum(days, 'used')) }}<em>度</em></strong>
        <small>所选区间 · {{ days.length }} 天</small>
      </article>
      <article class="metric">
        <div>日均用电<ChartColumn class="blue" /></div>
        <strong>{{ fmt(mean(valid)) }}<em>度</em></strong>
        <small>{{ valid.length ? '计入 ' + valid.length + ' 个记录日' : '暂无有效日期' }}</small>
      </article>
      <article class="metric">
        <div>累计充值<Wallet class="purple" /></div>
        <strong>{{ fmt(sum(days, 'recharge')) }}<em>元</em></strong>
        <small>共 {{ recent.length }} 个充值日</small>
      </article>
    </div>
    <div class="duo">
      <article>
        <header>
          <h2>每日用电趋势 <small>度</small></h2>
          <button class="link" @click="$emit('go', 1)">深入分析<ArrowUpRight /></button>
        </header>
        <Plot :x :dark :series="consumption" :details zoom />
      </article>
      <article class="compare">
        <header>
          <h2>周中与周末</h2>
          <small>日均用电</small>
        </header>
        <div v-for="(v, i) in comparison" :key="v.name" class="meter">
          <div>
            <component :is="i ? Coffee : BriefcaseBusiness" />{{ v.name }} <small>{{ v.n }} 天</small
            ><b>{{ fmt(v.avg) }} 度</b>
          </div>
          <div class="track">
            <i
              :style="{
                width: (100 * v.avg) / Math.max(...comparison.map((t) => t.avg), 1) + '%',
                background: i ? blue : teal,
              }"
            />
          </div>
        </div>
        <div class="insight">
          <CalendarRange />
          <div>
            周末日均较周中 <b>{{ percent(difference) }}</b
            ><small>{{ difference == null ? '可扩大区间以获得更多样本' : '周六、周日计入周末' }}</small>
          </div>
        </div>
      </article>
    </div>
    <div class="duo">
      <article>
        <header>
          <h2>剩余电量 <small>度</small></h2>
          <small>期末 {{ fmt(days.at(-1).balance) }} 度</small>
        </header>
        <Plot
          :x
          :dark
          :series="balance"
          :height="198"
          zoom
          :details="days.map((d) => (d.recharge ? '充值 ' + fmt(d.recharge) + ' 元' : ''))"
        />
      </article>
      <article>
        <header>
          <h2>最近充值</h2>
          <button class="link" @click="$emit('go', 2)">查看全部<ArrowRight /></button>
        </header>
        <div v-for="d in recent.slice(0, 4)" :key="d.day" class="payment">
          <Plus />
          <div>
            {{ d.day }}<small>{{ d.correction == null ? '自动推断' : '人工校正' }}</small>
          </div>
          <b>+¥{{ fmt(d.recharge) }}</b>
        </div>
        <p v-if="!recent.length" class="empty">区间内没有充值记录</p>
      </article>
    </div>
    <small class="note"
      ><Info />7 日均线取每个日期及之前 6 天内的统计日均值。预计可用天数按最近采样日前 7 天估算。</small
    >
  </div>
</template>
