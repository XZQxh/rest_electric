<script setup>
import { ref, computed, onMounted } from 'vue'
import { X } from '@lucide/vue'
import { fmt, parseAmount } from './stats.js'
const p = defineProps(['day', 'save', 'preview'])
const emit = defineEmits(['close'])
const modal = ref(),
  value = ref(fmt(p.day.recharge)),
  mode = ref('edit'),
  saving = ref(false),
  error = ref('')
const cents = computed(() => parseAmount(value.value, p.day))
const amount = computed(() => (mode.value === 'reset' ? p.day.estimated : cents.value))
onMounted(() => modal.value.showModal())
async function confirm() {
  if (p.preview || saving.value || amount.value == null) return
  saving.value = true
  error.value = ''
  try {
    await p.save(p.day.day, mode.value === 'reset' ? null : cents.value)
    emit('close')
  } catch {
    error.value = '未能确认保存结果，请检查网络和权限，刷新后核对。'
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <dialog ref="modal" @cancel.prevent="!saving && emit('close')">
    <header>
      <h2>
        {{ mode === 'edit' ? '校正当天充值' : mode === 'reset' ? '恢复自动推断？' : '确认校正充值？' }}
      </h2>
      <button class="icon" aria-label="关闭" :disabled="saving" @click="emit('close')"><X /></button>
    </header>
    <p>{{ day.day }} · 系统推断 ¥{{ fmt(day.estimated) }}</p>
    <form v-if="mode === 'edit'" @submit.prevent="mode = 'confirm'">
      <label>当天充值总额（元）<input v-model="value" inputmode="decimal" required autofocus /></label>
      <p v-if="cents === null" class="alert">
        请输入非负金额，最多 7 位整数和 2 位小数，校正后用电量不能为负。
      </p>
      <div class="dialogBtns">
        <button v-if="day.correction != null" type="button" class="control" @click="mode = 'reset'">
          恢复估算</button
        ><button class="primary" :disabled="cents == null">下一步</button>
      </div>
    </form>
    <template v-else>
      <p>
        充值额从 ¥{{ fmt(day.recharge) }} 调整为 ¥{{ fmt(amount) }}，用电量变为
        {{ fmt(day.used + amount - day.recharge) }} 度。仅影响云端报告，原始余额不变。
      </p>
      <p v-if="preview">测试预览为只读模式，不能保存。</p>
      <p v-if="error" role="alert" class="alert">{{ error }}</p>
      <div class="dialogBtns">
        <button
          class="control"
          @click="mode = 'edit'; error = ''"
          :disabled="saving"
        >
          返回
        </button>
        <button class="primary" :disabled="preview || saving" @click="confirm">
          {{ saving ? '保存中…' : '确认保存' }}
        </button>
      </div>
    </template>
  </dialog>
</template>
