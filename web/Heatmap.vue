<script setup>
import { ref, shallowRef, computed, watch, onMounted } from 'vue'
import { weeks, dow, shift, diff, fmt, labels } from './stats.js'
const p = defineProps(['days', 'grid', 'clean'])
const years = computed(() => [...new Set(p.days.map((d) => d.day.slice(0, 4)))].reverse())
const year = ref(years.value[0]),
  active = shallowRef(null)
watch(years, () => {
  if (!years.value.includes(year.value)) year.value = years.value[0]
})
watch([year, () => p.days, () => p.grid], () => (active.value = null))
const cells = computed(() => {
  if (p.grid)
    return p.grid.flatMap((line, i) =>
      line.map((v, h) => ({
        col: h + 2,
        row: i + 2,
        text: weeks[i] + ' ' + h + ' 时',
        value: v.rate,
        flag: v.flag,
        detail: v.n ? v.n + ' 个区间' + (v.flag ? ' · 含标记日' : '') : '',
      })),
    )
  const first = year.value + '-01-01',
    offset = dow(first),
    index = new Map(p.days.map((d) => [d.day, d]))
  return Array.from({ length: diff(year.value + '-12-31', first) + 1 }, (_, i) => {
    const day = shift(first, i),
      d = index.get(day)
    return {
      col: Math.floor((offset + i) / 7) + 2,
      row: ((offset + i) % 7) + 2,
      text: day,
      value: d?.samples.length ? d.used : null,
      flag: !!d?.flags.length,
      detail: d?.flags.map((f) => labels[f] || f).join(' · ') || '',
      label: day.endsWith('01') ? Number(day.slice(5, 7)) + '月' : '',
    }
  })
})
const peak = computed(() => Math.max(...cells.value.map((c) => c.value ?? 0), 1))
const level = (c) =>
  c.value == null ? 'missing' : c.value === 0 ? 'zero' : 'l' + Math.ceil((c.value / peak.value) * 5)
const describe = (c) =>
  [
    c.text,
    c.value == null ? '无样本' : fmt(c.value, p.grid ? 3 : 2) + (p.grid ? ' 度/小时' : ' 度'),
    c.detail,
  ]
    .filter(Boolean)
    .join(' · ')
const scroll = ref()
function reveal() {
  const el = scroll.value
  if (!el || p.grid) return
  const visible = el.querySelectorAll('button.recorded')
  const last = visible[visible.length - 1]
  el.scrollLeft = last ? last.offsetLeft + last.offsetWidth + 8 - el.clientWidth : 0
}
onMounted(reveal)
watch(cells, reveal, { flush: 'post' })
</script>
<template>
  <article>
    <header>
      <h2>{{ grid ? '星期 × 小时' : '年度用电日历' }}</h2>
      <select v-if="!grid" aria-label="日历年份" v-model="year">
        <option v-for="y in years" :key="y">{{ y }}</option>
      </select>
      <small v-else>平均扣电速度 · 度 / 小时</small>
    </header>
    <p v-if="!grid">显示筛选范围内的每日用电总量，含标记日。未采样日不着色。</p>
    <div class="scroll heatScroll" ref="scroll">
      <div class="heat" :class="{ hours: grid }">
        <span
          v-for="(day, i) in weeks"
          :key="day"
          class="rowLabel"
          :style="{ gridColumn: 1, gridRow: i + 2 }"
          >{{ day }}</span
        >
        <template v-if="grid"
          ><span v-for="i in 24" :key="i" :style="{ gridColumn: i + 1, gridRow: 1 }">{{
            i - 1
          }}</span></template
        >
        <template v-else
          ><span
            v-for="c in cells.filter((c) => c.label)"
            :key="c.text"
            :style="{ gridColumn: c.col, gridRow: 1 }"
            >{{ c.label }}</span
          ></template
        >
        <button
          v-for="c in cells"
          :key="c.text"
          :aria-label="describe(c)"
          :title="describe(c)"
          :class="[level(c), { flag: c.flag, recorded: c.value != null, selected: active === c }]"
          :style="{ gridColumn: c.col, gridRow: c.row }"
          @mouseenter="active = c"
          @focus="active = c"
          @click="active = c"
        ></button>
      </div>
    </div>
    <div class="heatfoot">
      <span>{{ active ? describe(active) : '悬停或轻触色块查看详情' }}</span>
      <div>
        <i class="missing" />无样本<i class="zero" />零<i class="flag" />标记　低<i
          v-for="i in 5"
          :key="i"
          :class="'l' + i"
        />高
      </div>
    </div>
  </article>
</template>
