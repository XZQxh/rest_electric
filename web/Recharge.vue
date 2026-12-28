<script setup>
import { computed } from 'vue'
import { fmt, sum, diff, groups } from './stats.js'
import { shared, money } from './metrics.js'
import Records from './Records.vue'
import Plot from './Plot.vue'
const p = defineProps(shared)
const charges = computed(() => p.days.filter((d) => d.recharge > 0))
const months = computed(() => groups(p.days, '月', false))
const interval = computed(() =>
  charges.value.length > 1
    ? (diff(charges.value.at(-1).day, charges.value[0].day) / (charges.value.length - 1)).toFixed(1) + ' 天'
    : '—',
)
</script>
<template>
  <div class="stack">
    <article>
      <header>
        <h2>充值汇总</h2>
        <small
          >最近充值 · {{ charges.at(-1)?.day || '—' }}
          {{ charges.length ? '¥' + fmt(charges.at(-1).recharge) : '' }}</small
        >
      </header>
      <div class="stats">
        <div>
          累计充值<b>¥{{ fmt(sum(days, 'recharge')) }}</b>
        </div>
        <div>
          充值日数<b>{{ charges.length }} 天</b>
        </div>
        <div>
          每次平均（按日）<b>{{
            charges.length ? '¥' + fmt(sum(days, 'recharge') / charges.length) : '—'
          }}</b>
        </div>
        <div>
          平均充值间隔<b>{{ interval }}</b>
        </div>
      </div>
      <p>同一天多笔充值合并为一次。汇总取校正后金额，明细保留校正为零的记录。</p>
    </article>
    <article>
      <h2>月度充值</h2>
      <Plot
        :height="175"
        :x="months.map((d) => d.day)"
        :series="[
          money(
            '充值金额（元）',
            months.map((d) => d.recharge),
          ),
        ]"
        :dark
        zoom
      />
    </article>
    <Records :days :save :preview charges />
  </div>
</template>
