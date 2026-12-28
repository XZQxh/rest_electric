<script setup>
import { ref, computed } from 'vue'
import { groups, monthChanges, dow, mean, weeks, fmt, percent, compare, change } from './stats.js'
import { hourly } from './intervals.js'
import { daily, line, teal, blue, orange, shared } from './metrics.js'
import Plot from './Plot.vue'
import Heatmap from './Heatmap.vue'
const p = defineProps(shared)
const tab = ref('时段分布'),
  unit = ref('月')
const rates = computed(() => hourly(p.days, p.clean))
const hourlySummary = computed(() => {
  const { coverage, slots, excluded } = rates.value
  const text = []
  if (coverage === 0) text.push('没有可用的一小时区间。')
  if (coverage === 1) {
    const h = slots.findIndex(b => b.n)
    text.push(`只有 ${h} 时至${h === 23 ? '次日 0' : ' ' + (h + 1)} 时有一小时样本，其他时段缺少样本，不能按零用电解读。`)
  }
  if (excluded.one) text.push(`「排除标记日」隐藏了 ${excluded.one} 个一小时区间，切换到「全部数据」可查看。`)
  return text.join('')
})
const hourNames = Array.from({ length: 24 }, (_, h) => h + '时')
const byHour = (name, values, color, draw = daily) =>
  draw(
    name,
    values.map((b) => b.rate),
    color,
    { precision: 3, unit: '度/小时' },
  )
const daysByWeek = computed(() => weeks.map((_, i) => mean(p.valid.filter((d) => dow(d.day) === i))))
const comparison = computed(() => compare(p.valid))
const trend = computed(() => groups(p.days, unit.value, p.clean))
const changes = computed(() => monthChanges(p.days))
const describe = (b) => (b ? b.h + ' 时 · ' + fmt(b.rate, 3) + ' 度/时' : '—')
</script>
<template>
  <div class="stack">
    <div class="segments" style="order: -2">
      <button
        v-for="v in ['时段分布', '星期对比', '热力图', '长期趋势']"
        :key="v"
        :class="{ chosen: tab === v }"
        @click="tab = v"
      >
        {{ v }}
      </button>
    </div>
    <template v-if="tab === '时段分布'">
      <article
        v-if="rates.bands.length"
        :style="{ order: rates.bands.length > rates.coverage ? -1 : 0 }"
        class="long-spans"
      >
        <header>
          <h2>两小时与跨夜扣电分布</h2>
          <small>{{ rates.two.n + rates.overnight.n }} 个有效区间 · {{ rates.bands.length }} 个时段</small>
        </header>
        <Plot
          :x="rates.bands.map(b => b.label)"
          :series="[byHour('区间平均扣电速度（度/小时）', rates.bands, blue)]"
          :dark
          :details="rates.bands.map(b => b.n + ' 个区间 · 平均跨度 ' + (b.hours / b.n).toFixed(2) + ' 小时')"
        />
        <p>按采样起止小时分组，跨夜单列。每根柱子表示整个区间的平均速度，无法区分其中各小时的用电量。</p>
      </article>
      <article :style="{ order: rates.bands.length > rates.coverage ? 0 : -1 }">
        <header>
          <h2>24 小时扣电分布</h2>
          <small>{{ rates.one.n }} 个有效区间 · 覆盖 {{ rates.coverage }} / 24 小时</small>
        </header>
        <p v-if="hourlySummary" class="sample-note">{{ hourlySummary }}</p>
        <Plot
          v-if="rates.one.n"
          :x="hourNames"
          :series="[byHour('平均扣电速度（度/小时）', rates.slots, teal)]"
          :dark
          :details="rates.slots.map((b) => b.n + ' 个区间')"
        />
        <div v-if="rates.one.n" class="stats">
          <div>
            日间 · 08–22 时<b>{{ fmt(rates.day.rate, 3) }} 度/时</b>
          </div>
          <div>
            夜间 · 22–08 时<b>{{ fmt(rates.night.rate, 3) }} 度/时</b>
          </div>
          <div>
            样本高峰<b>{{ describe(rates.peak) }}</b>
          </div>
          <div>
            样本低谷<b>{{ describe(rates.low) }}</b>
          </div>
        </div>
        <p v-if="rates.one.n">高低谷只比较各有至少 3 个样本的小时。可比较时段不足两个或速度相同时显示「—」。</p>
      </article>
      <article>
        <h2>采样间隔与可信度</h2>
        <div class="stats">
          <div
            v-for="[name, b] in [
              ['约 1 小时', rates.one],
              ['约 2 小时', rates.two],
              ['跨夜 22–08 时', rates.overnight],
            ]"
            :key="name"
          >
            {{ name }} · {{ b.n }} 段<b>{{ fmt(b.rate, 3) }} 度/时</b>
          </div>
          <div>
            跳过的区间<b>{{ rates.skipped }} 段</b>
          </div>
        </div>
        <p>
          按相邻余额降幅合计除以实际小时数，含持平区间。小时图按起点归类，仅使用相隔 45–75
          分钟且跨一个整点的读数。两小时与整夜区间独立汇总。
        </p>
        <p>
          跳过不规则或缺测区间 {{ rates.excluded.irregular }} 段、余额上升 {{ rates.excluded.rise }} 段、标记日相关区间
          {{ rates.excluded.flagged }} 段。{{ clean ? '当天通常标为非完整日，起点或终点在标记日的区间均排除。' : '' }}
          延迟扣费和未识别的充值会影响结果，扣电时段不一定是实际使用时段。
        </p>
      </article>
    </template>
    <template v-else-if="tab === '星期对比'">
      <div class="duo">
        <article>
          <h2>星期分布</h2>
          <Plot :x="weeks" :series="[daily('日均用电（度）', daysByWeek)]" :dark />
        </article>
        <article>
          <h2>周中与周末</h2>
          <div v-for="v in comparison" :key="v.name" class="stats">
            <div>
              {{ v.name }} · {{ v.n }} 天<b>均值 {{ fmt(v.avg) }} 度</b>
            </div>
            <div>
              中位数<b>{{ fmt(v.median) }} 度</b>
            </div>
          </div>
          <p>周末日均较周中 {{ percent(change(comparison[1].avg, comparison[0].avg)) }}</p>
        </article>
      </div>
      <article>
        <h2>小时扣电速度 <small>度 / 小时</small></h2>
        <p v-if="hourlySummary">{{ hourlySummary }}</p>
        <Plot
          :x="hourNames"
          :dark
          :series="[byHour('周中', rates.types[0], teal, line), byHour('周末', rates.types[1], blue, line)]"
          :details="hourNames.map((_, h) => rates.types.map((t) => t[h].n).join(' / ') + ' 段')"
        />
      </article>
    </template>
    <template v-else-if="tab === '热力图'">
      <Heatmap :days />
      <p v-if="hourlySummary" class="sample-note">{{ hourlySummary }}</p>
      <Heatmap :days :grid="rates.grid" :clean />
    </template>
    <template v-else>
      <article>
        <header>
          <h2>用电与充值</h2>
          <div class="segments">
            <button
              v-for="u in ['日', '周', '月']"
              :key="u"
              @click="unit = u"
              :class="{ chosen: unit === u }"
            >
              按{{ u }}
            </button>
          </div>
        </header>
        <Plot
          :x="trend.map((d) => d.day)"
          :dark
          zoom
          :series="[
            daily(
              '用电（度）',
              trend.map((d) => d.used),
            ),
            line(
              '充值（元）',
              trend.map((d) => d.recharge),
              blue,
              { unit: '元' },
            ),
            line(
              '日均用电（度，右轴）',
              trend.map((d) => d.avg),
              orange,
              { right: true },
            ),
          ]"
        />
        <p>按筛选范围汇总，周一为每周起点。首尾可能为不完整周期。</p>
        <div v-if="changes" class="stats">
          <div>
            最近完整月<b>{{ changes.day }}</b>
          </div>
          <div>
            用电环比<b>{{ percent(changes.mom) }}</b>
          </div>
          <div>
            用电同比<b>{{ percent(changes.yoy) }}</b>
          </div>
        </div>
        <p v-if="!changes || changes.mom == null || changes.yoy == null">
          环比、同比需在范围内包含完整的对应月份，基期为零时不计算变化率。
        </p>
      </article>
      <Heatmap :days />
    </template>
  </div>
</template>
<style scoped>
.sample-note {
  padding: 10px 14px;
  background: var(--tint);
  color: var(--brand);
  border-radius: 9px;
}
</style>
