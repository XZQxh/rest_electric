<script setup>
import { computed } from 'vue'
import { shared } from './metrics.js'
import { eligible, fmt, labels, mean, shift } from './stats.js'
const p = defineProps(shared)
defineEmits(['clean'])
const good = computed(() => eligible(p.days, true))
const flagged = computed(() => p.days.filter((d) => d.flags.length).reverse())
const index = computed(() => new Map(p.all.map((d) => [d.day, d])))
</script>
<template>
  <div class="stack">
    <article>
      <header>
        <h2>样本质量</h2>
        <label class="check"
          ><input
            type="checkbox"
            :checked="clean"
            @change="$emit('clean', $event.target.checked)"
          />排除标记日</label
        >
      </header>
      <div class="stats">
        <div>
          未标记日占比<b>{{ ((100 * good.length) / days.length).toFixed(1) }}%</b>
        </div>
        <div>
          全部日均<b>{{ fmt(mean(days)) }} 度</b>
        </div>
        <div>
          排除后日均<b>{{ fmt(mean(good)) }} 度</b>
        </div>
        <div>
          排除后变化<b>{{ good.length ? fmt(mean(good) - mean(days)) + ' 度' : '—' }}</b>
        </div>
      </div>
      <p>
        标记由采集端提供，可能与未结束的当天、缺少读数或延迟结算有关。零扣电可能是真实情况。切换口径仅影响均值、分布与估算，保留全部对账总量。
      </p>
    </article>
    <article>
      <header>
        <h2>
          待核查日期 <small>{{ flagged.length }} 天</small>
        </h2>
        <small>用电量 · 度</small>
      </header>
      <div v-if="flagged.length" class="scroll">
        <table>
          <thead>
            <tr>
              <th>日期</th>
              <th>标记</th>
              <th>采样数</th>
              <th>前一天</th>
              <th>当天原始</th>
              <th>当天报告</th>
              <th>后一天</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in flagged" :key="d.day">
              <td>{{ d.day }}</td>
              <td>
                <span v-for="f in d.flags" :key="f" class="warn">{{ labels[f] || f }}</span>
              </td>
              <td>{{ d.samples.length }}</td>
              <td>{{ fmt(index.get(shift(d.day, -1))?.used) }}</td>
              <td>{{ fmt(d.used - d.recharge + d.estimated) }}</td>
              <td>{{ fmt(d.used) }}</td>
              <td>{{ fmt(index.get(shift(d.day, 1))?.used) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="empty" v-else>区间内没有标记日</p>
      <small>当天原始用电为充值校正前的估算，前后两天采用报告值。</small>
    </article>
  </div>
</template>
