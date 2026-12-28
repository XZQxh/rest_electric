<script setup>
import { ref, computed, watch } from 'vue'
import { ArrowUpDown, Download, ChevronLeft, ChevronRight } from '@lucide/vue'
import { stamp, fmt, csv, labels } from './stats.js'
import Correction from './Correction.vue'
const p = defineProps(['days', 'save', 'preview', 'charges', 'raw'])
const filter = ref('全部'),
  sort = ref('time'),
  desc = ref(true),
  page = ref(1),
  editing = ref(null)
const limit = 15
const filtered = computed(() =>
  p.days.filter((d) => {
    const income = d.recharge > 0 || d.estimated > 0 || d.correction != null
    if (p.charges) return income
    return filter.value === '全部' || (filter.value === '充值' ? income : d.flags.length > 0)
  }),
)
const records = computed(() => {
  const data = p.raw
    ? filtered.value.flatMap((d) =>
        d.samples.map(([t, balance]) => ({ time: stamp(t), balance, flags: d.flags, day: d.day })),
      )
    : [...filtered.value]
  const key = sort.value === 'time' && !p.raw ? 'day' : sort.value
  return data.sort((a, b) => (desc.value ? -1 : 1) * (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0))
})
const pages = computed(() => Math.max(1, Math.ceil(records.value.length / limit)))
const visible = computed(() => records.value.slice((page.value - 1) * limit, page.value * limit))
watch([records, filter], () => (page.value = 1))
function order(key) {
  desc.value = key === sort.value ? !desc.value : true
  sort.value = key
}
function download() {
  const blob = new Blob([csv(records.value, p.raw)], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download =
    (p.preview ? '测试样本-' : '') +
    (p.raw ? '原始读数' : p.charges ? '充值记录' : '用电明细') +
    '-' +
    p.days[0].day +
    '-' +
    p.days.at(-1).day +
    '.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
</script>
<template>
  <article>
    <header>
      <h2>
        {{ charges ? '充值明细' : raw ? '采样记录' : '用电明细' }} <small>{{ records.length }} 条</small>
      </h2>
      <div class="actions">
        <select v-if="!charges" v-model="filter" aria-label="筛选记录">
          <option>全部</option>
          <option>标记日</option>
          <option>充值</option>
        </select>
        <button class="control" :disabled="!records.length" @click="download"><Download />导出 CSV</button>
      </div>
    </header>
    <div class="scroll" v-if="records.length">
      <table class="records">
        <thead>
          <tr>
            <th>
              <button @click="order('time')">
                {{ raw ? '采样时间（北京时间）' : '日期' }}<ArrowUpDown />
              </button>
            </th>
            <th v-if="!charges">
              <button @click="order('balance')">余额（度）<ArrowUpDown /></button>
            </th>
            <th v-if="!raw">
              <button @click="order('used')">用电（度）<ArrowUpDown /></button>
            </th>
            <th v-if="charges">推断（元）</th>
            <th v-if="!raw">
              <button @click="order('recharge')">充值（元）<ArrowUpDown /></button>
            </th>
            <th v-if="!raw && !charges">采样数</th>
            <th>{{ charges ? '来源' : '日期标记' }}</th>
            <th v-if="!raw">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(d, i) in visible" :key="i">
            <td class="recordDay">{{ raw ? d.time : d.day }}</td>
            <td v-if="!charges" data-label="余额（度）">{{ fmt(d.balance) }}</td>
            <td v-if="!raw" data-label="用电（度）">{{ fmt(d.used) }}</td>
            <td v-if="charges" data-label="推断（元）">{{ fmt(d.estimated) }}</td>
            <td v-if="!raw" data-label="充值（元）">
              {{ fmt(d.recharge) }}<span v-if="!charges && d.correction != null" class="tag">人工</span>
            </td>
            <td v-if="!raw && !charges" data-label="采样数">{{ d.samples.length }}</td>
            <td v-if="charges" data-label="来源">
              <span :class="{ tag: d.correction != null }">{{
                d.correction == null ? '自动推断' : '人工校正'
              }}</span>
            </td>
            <td v-else class="recordFlags" data-label="日期标记">
              <span class="warn" v-for="f in d.flags" :key="f">{{ labels[f] || f }}</span
              >{{ !d.flags.length ? '—' : '' }}
            </td>
            <td v-if="!raw" class="recordAction">
              <button class="link" @click="editing = d">校正充值</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else class="empty">没有符合条件的记录</div>
    <div class="pager" v-if="pages > 1">
      <button class="control" aria-label="上一页" :disabled="page === 1" @click="page--">
        <ChevronLeft /></button
      >{{ page }} / {{ pages
      }}<button class="control" aria-label="下一页" :disabled="page >= pages" @click="page++">
        <ChevronRight />
      </button>
    </div>
    <Correction v-if="editing" :day="editing" :save :preview @close="editing = null" />
  </article>
</template>
