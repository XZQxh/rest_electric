<script setup>
import { ref } from 'vue'
import { Mail, LockKeyhole, Eye, EyeOff, ArrowRight, LoaderCircle } from '@lucide/vue'
defineProps(['configured', 'busy', 'error'])
const emit = defineEmits(['login'])
const email = ref(''),
  password = ref(''),
  visible = ref(false)
const dev = import.meta.env.DEV
function submit() {
  emit('login', email.value, password.value)
  password.value = ''
  visible.value = false
}
</script>
<template>
  <main class="login">
    <div class="landscape" aria-hidden="true"></div>
    <form @submit.prevent="submit">
      <div class="brand"><img src="/mark.svg" alt="" />Rest Electric</div>
      <h1>欢迎回来</h1>
      <p>登录以查看宿舍用电数据</p>
      <label
        >邮箱地址
        <div class="field">
          <Mail /><input
            placeholder="name@example.com"
            type="email"
            v-model.trim="email"
            required
            autocomplete="username"
          /></div
      ></label>
      <label
        >密码
        <div class="field">
          <LockKeyhole /><input
            :type="visible ? 'text' : 'password'"
            placeholder="请输入密码"
            required
            autocomplete="current-password"
            v-model="password"
          /><button
            type="button"
            class="icon"
            :aria-label="visible ? '隐藏密码' : '显示密码'"
            @click="visible = !visible"
          >
            <EyeOff v-if="visible" /><Eye v-else />
          </button></div
      ></label>
      <p class="alert" role="alert" v-if="error || !configured">
        {{ error || '请配置 Supabase URL 和 publishable key' }}
      </p>
      <button class="primary" :disabled="busy || !configured">
        {{ busy ? '登录中…' : '登录' }}<LoaderCircle v-if="busy" class="spin" /><ArrowRight v-else />
      </button>
      <a v-if="dev" href="?preview" class="demo">使用测试样本预览界面</a>
    </form>
  </main>
</template>
