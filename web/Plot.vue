<script setup>
import { ref, onMounted, onBeforeUnmount, watch, computed } from 'vue'
import { init, use, graphic } from 'echarts/core'
import { BarChart, LineChart, ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { ZoomIn, ZoomOut, RotateCcw } from '@lucide/vue'
use([BarChart, LineChart, ScatterChart, GridComponent, TooltipComponent, DataZoomComponent, CanvasRenderer])
const props = defineProps({
  x: Array,
  series: Array,
  dark: Boolean,
  details: Array,
  height: { default: 242 },
  zoom: Boolean,
})
const target = ref(),
  hidden = ref([])
let chart, observer
const empty = computed(() => props.series.every((s) => s.data.every((v) => v == null)))
function toggle(name) {
  if (hidden.value.includes(name)) hidden.value = hidden.value.filter((n) => n !== name)
  else if (hidden.value.length < props.series.length - 1) hidden.value.push(name)
}
function draw() {
  if (!chart) return
  const { x, dark, series, details } = props
  const text = dark ? '#a1b4b6' : '#79868f',
    grid = dark ? '#2c4146' : '#e6ecee'
  const active = series.filter((s) => !hidden.value.includes(s.name))
  const scale = active.some((s) => s.right)
  const yAxis = [false, true].slice(0, scale ? 2 : 1).map((right) => ({
    type: 'value',
    position: right ? 'right' : 'left',
    splitNumber: 4,
    axisLabel: { color: text, fontSize: 11, hideOverlap: true },
    splitLine: { show: !right, lineStyle: { color: grid, type: 'dashed' } },
  }))
  chart.setOption(
    {
      animationDuration: 280,
      animation: !matchMedia('(prefers-reduced-motion: reduce)').matches,
      grid: { left: 4, right: 8, top: 15, bottom: 3, containLabel: true },
      xAxis: {
        type: 'category',
        data: x,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: grid } },
        axisLabel: {
          color: text,
          fontSize: 11,
          margin: 13,
          hideOverlap: true,
          formatter: (v) => (/^\d{4}-\d\d-\d\d$/.test(v) ? v.slice(5).replace('-', '/') : v),
        },
      },
      yAxis,
      tooltip: {
        trigger: 'axis',
        confine: true,
        renderMode: 'richText',
        backgroundColor: dark ? '#293f42' : '#fff',
        borderWidth: 0,
        padding: 12,
        textStyle: { color: dark ? '#ecffff' : '#20313d', fontSize: 12 },
        axisPointer: { type: 'shadow', shadowStyle: { color: '#8198a318' } },
        formatter: (points) => {
          const i = points[0]?.dataIndex
          if (i == null) return ''
          return [
            x[i],
            ...active
              .filter((s) => s.data[i] != null)
              .map(
                (s) =>
                  s.name + '    ' + (s.data[i] / 100).toFixed(s.precision ?? 2) + ' ' + (s.unit ?? '度'),
              ),
            details?.[i],
          ]
            .filter(Boolean)
            .join('\n')
        },
      },
      dataZoom: props.zoom
        ? [
            {
              type: 'inside',
              zoomOnMouseWheel: 'ctrl',
              moveOnMouseMove: true,
              preventDefaultMouseMove: false,
              minValueSpan: 1,
            },
          ]
        : [],
      series: active.map((s) => ({
        type: s.type || 'bar',
        name: s.name,
        yAxisIndex: s.right ? 1 : 0,
        data: s.data.map((v) => (v == null ? null : v / 100)),
        barMaxWidth: 38,
        barWidth: s.type ? undefined : '58%',
        showSymbol:
          s.type === 'line' &&
          (x.length < 10 ||
            s.data.some((v, i) => v != null && s.data[i - 1] == null && s.data[i + 1] == null)),
        symbol: 'circle',
        symbolSize: s.type === 'scatter' ? 9 : 5,
        smooth: s.area ? 0.14 : false,
        itemStyle: {
          color: s.color,
          borderRadius: [4, 4, 0, 0],
          opacity: 1,
          ...(s.type === 'scatter' ? { borderColor: dark ? '#172729' : '#fff', borderWidth: 2 } : {}),
        },
        lineStyle: { width: 2.5 },
        z: s.type === 'scatter' ? 5 : s.type === 'line' ? 3 : 1,
        areaStyle: s.area
          ? {
              color: new graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: s.color + '4a' },
                { offset: 1, color: s.color + '02' },
              ]),
            }
          : undefined,
      })),
    },
    true,
  )
}
function zoomBy(factor) {
  const { start, end } = chart.getOption().dataZoom[0]
  const w = Math.min(100, (end - start) * factor),
    left = Math.min(100 - w, Math.max(0, (start + end - w) / 2))
  chart.dispatchAction({ type: 'dataZoom', start: left, end: left + w })
}
watch(
  () => props.series,
  () => {
    hidden.value = []
  },
)
watch([() => props.series, () => props.dark, () => props.x, hidden], draw, { flush: 'post' })
onMounted(() => {
  chart = init(target.value)
  draw()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(target.value)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>
<template>
  <div class="plot">
    <div class="legend">
      <button
        v-for="s in series"
        :key="s.name"
        :aria-pressed="!hidden.includes(s.name)"
        @click="toggle(s.name)"
      >
        <i :class="s.type" :style="{ background: s.color }" />{{ s.name }}
      </button>
      <div v-if="zoom && x.length > 2 && !empty" class="zoom">
        <button title="放大" @click="zoomBy(0.6)"><ZoomIn /></button>
        <button title="缩小" @click="zoomBy(1.6)"><ZoomOut /></button>
        <button title="重置缩放" @click="zoomBy(100000)"><RotateCcw /></button>
      </div>
    </div>
    <div class="graph" :style="{ height: height + 'px' }">
      <div ref="target" v-show="!empty" role="img" :aria-label="series.map((s) => s.name).join('、')" />
      <small v-if="empty">当前范围没有符合条件的样本</small>
    </div>
  </div>
</template>
