<script setup>
import { ref } from 'vue'
import Records from './Records.vue'
import { shared } from './metrics.js'
defineProps(shared)
const raw = ref(false)
</script>
<template>
  <div class="stack">
    <div class="segments">
      <button :class="{ chosen: !raw }" @click="raw = false">每日汇总</button
      ><button :class="{ chosen: raw }" @click="raw = true">原始读数</button>
    </div>
    <Records :key="String(raw)" :days :save :preview :raw />
    <small>导出包含当前筛选和排序下的全部页。原始读数按所属日期筛选，不受人工校正影响。</small>
  </div>
</template>
