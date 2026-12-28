<script setup>
import { ref, computed, watch, defineAsyncComponent, onMounted, onUnmounted } from 'vue'
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Wallet,
  History,
  ShieldCheck,
  Sun,
  Moon,
  Monitor,
  LogOut,
  RefreshCw,
  CalendarDays,
  ChevronDown,
  Check,
  Inbox,
  SlidersHorizontal,
  UserRound,
} from '@lucide/vue'
import Login from './Login.vue'
import { preview, useReport } from './data.js'
import { stamp, today, range, periods, between, eligible } from './stats.js'

const { configured, signed, busy, loading, error, rows, login, logout, load, save } = useReport()
const nav = [
  ['用电概览', '概览', LayoutDashboard, defineAsyncComponent(() => import('./Overview.vue'))],
  ['用电分析', '分析', ChartNoAxesCombined, defineAsyncComponent(() => import('./Analysis.vue'))],
  ['充值记录', '充值', Wallet, defineAsyncComponent(() => import('./Recharge.vue'))],
  ['历史记录', '历史', History, defineAsyncComponent(() => import('./History.vue'))],
  ['数据质量', '质量', ShieldCheck, defineAsyncComponent(() => import('./Quality.vue'))],
]
const page = ref(0),
  menu = ref(''),
  now = ref(Date.now()),
  root = document.documentElement
const themes = [
  ['浅色', Sun],
  ['深色', Moon],
  ['跟随系统', Monitor],
]
const theme = ref(localStorage.getItem('re-theme') || '跟随系统')
const clean = ref(localStorage.getItem('re-clean') !== 'false')
const system = matchMedia('(prefers-color-scheme: dark)')
const isDark = ref(system.matches)
const sync = () => (isDark.value = system.matches)
const dark = computed(() => theme.value === '深色' || (theme.value === '跟随系统' && isDark.value))
watch(
  [theme, dark, clean],
  () => {
    root.dataset.mode = dark.value ? 'dark' : 'light'
    localStorage.setItem('re-theme', theme.value)
    localStorage.setItem('re-clean', clean.value)
  },
  { immediate: true },
)
const current = computed(() => stamp(now.value).slice(0, 10))
const period = ref('近30天'),
  custom = ref(range('近30天', today())),
  draft = ref([])
const dates = computed(() => range(period.value, current.value, rows.value?.[0]?.day, custom.value))
const days = computed(() => between(rows.value ?? [], dates.value))
const valid = computed(() => eligible(days.value, clean.value))
const latest = computed(() => rows.value?.findLast((d) => d.samples.length))
const lastTime = computed(() => latest.value?.samples.at(-1)[0])
const stale = computed(() => !preview && now.value - Date.parse(lastTime.value) > 7200000)
const dateText = computed(() => dates.value.map((d) => d.replaceAll('-', '.')).join(' – '))
function toggle(key) {
  menu.value = menu.value === key ? '' : key
}
function choose(value) {
  if (value === '自定义') {
    draft.value = [...dates.value]
    menu.value = 'custom'
    return
  }
  period.value = value
  menu.value = ''
}
function apply() {
  custom.value = [...draft.value]
  period.value = '自定义'
  menu.value = ''
}
function go(i) {
  page.value = i
  menu.value = ''
  window.scrollTo(0, 0)
}
function refresh() {
  now.value = Date.now()
  load()
}
watch(signed, () => {
  go(0)
  period.value = '近30天'
  now.value = Date.now()
})
let timer
onMounted(() => {
  system.addEventListener('change', sync)
  timer = setInterval(() => (now.value = Date.now()), 60000)
})
onUnmounted(() => {
  clearInterval(timer)
  system.removeEventListener('change', sync)
})
</script>

<template>
  <div class="shell" @keydown.esc="menu = ''" @click="menu = ''">
    <aside :class="{ guest: !signed }">
      <div class="brand"><img src="/mark.svg" alt="" />Rest Electric</div>
      <template v-if="signed">
        <nav>
          <button
            v-for="([name, short, icon], i) in nav"
            :key="name"
            :class="{ active: page === i }"
            :aria-current="page === i ? 'page' : undefined"
            @click="go(i)"
          >
            <component :is="icon" /><span class="wide">{{ name }}</span
            ><span class="small">{{ short }}</span>
          </button>
        </nav>
      </template>
      <div class="foot">
        <div class="themes">
          <button
            v-for="[name, icon] in themes"
            :key="name"
            :title="name"
            :aria-label="name"
            :aria-pressed="theme === name"
            @click="theme = name"
          >
            <component :is="icon" />
          </button>
        </div>
        <div v-if="signed" class="user">
          <UserRound />
          <div>
            {{ preview ? '测试预览' : '个人账户' }}<small>{{ preview ? '本地 · 只读' : 'Viewer' }}</small>
          </div>
          <button
            class="icon"
            :aria-label="preview ? '返回登录' : '退出登录'"
            :title="preview ? '返回登录' : '退出登录'"
            @click="logout"
          >
            <LogOut />
          </button>
        </div>
      </div>
    </aside>
    <Login v-if="!signed" :configured :busy :error @login="login" />
    <main v-else class="workspace">
      <div class="mobilebar">
        <div class="brand"><img src="/mark.svg" alt="" />Rest Electric</div>
        <button
          class="icon"
          aria-label="切换主题"
          @click="theme = themes[(themes.findIndex((t) => t[0] === theme) + 1) % 3][0]"
        >
          <component :is="themes.find((t) => t[0] === theme)?.[1]" />
        </button>
        <button class="icon" :aria-label="preview ? '返回登录' : '退出登录'" @click="logout">
          <LogOut />
        </button>
      </div>
      <div class="container">
        <div v-if="preview" class="banner">
          本地界面预览 · 仅展示测试样本，未连接数据库<button @click="logout">返回登录</button>
        </div>
        <header class="top">
          <div>
            <h1>{{ nav[page][0] }}</h1>
            <small v-if="lastTime" class="status"
              ><i :class="{ stale }" />{{ stale ? '超过 2 小时未更新' : '最近采样' }} ·
              {{ stamp(lastTime).slice(0, 16) }} <span>北京时间</span></small
            >
            <small v-else>{{ loading ? '正在获取读数…' : '暂无采样' }}</small>
          </div>
          <div class="actions">
            <div class="pop" @click.stop>
              <button class="control" aria-label="统计口径" title="统计口径" @click="toggle('clean')">
                <SlidersHorizontal /><span v-if="period !== '自定义'">{{
                  clean ? '排除标记日' : '全部数据'
                }}</span>
              </button>
              <div v-if="menu === 'clean'" class="popup">
                <b>平均值与分布统计</b>
                <button
                  v-for="v in [true, false]"
                  :key="String(v)"
                  @click="clean = v; menu = ''"
                >
                  {{ v ? '排除标记日' : '包含全部数据' }}<Check v-if="clean === v" />
                </button>
                <small>总用电、总充值与历史明细始终保留所有日期。</small>
              </div>
            </div>
            <div class="pop dates" @click.stop>
              <button class="control" @click="toggle('range')" :title="dateText">
                <CalendarDays />{{ period === '自定义' ? dateText : period }}<ChevronDown />
              </button>
              <div v-if="menu === 'range'" class="popup">
                <small>{{ dateText }}</small>
                <button v-for="p in periods" :key="p" @click="choose(p)">
                  {{ p }}<Check v-if="p === period" />
                </button>
              </div>
              <form v-if="menu === 'custom'" class="popup" @submit.prevent="apply">
                <label v-for="(_, i) in draft" :key="i"
                  >{{ i ? '结束日期' : '开始日期'
                  }}<input required type="date" v-model="draft[i]" min="1900-01-01" :max="current"
                /></label>
                <small v-if="draft[0] > draft[1]">开始日期不能晚于结束日期</small>
                <button class="primary" :disabled="draft[0] > draft[1]">应用范围</button>
              </form>
            </div>
            <button
              class="control refresh"
              aria-label="刷新数据"
              title="刷新数据"
              :disabled="loading"
              @click="refresh"
            >
              <RefreshCw :class="{ spin: loading }" />
            </button>
          </div>
        </header>
        <div class="alert" role="alert" v-if="error">
          {{ error }} <button @click="refresh" :disabled="loading">重试</button>
        </div>
        <div v-if="!rows && loading" class="skeleton" aria-label="正在载入">
          <div v-for="i in 6" :key="i" />
        </div>
        <component
          v-else-if="days.length"
          :is="nav[page][3]"
          :all="rows"
          :days
          :valid
          :clean
          :latest
          :dark
          :dates
          :save
          :preview
          @go="go"
          @clean="clean = $event"
        />
        <section v-else-if="rows" class="empty">
          <Inbox />
          <h2>此范围暂无记录</h2>
          <span>{{ dateText }}</span
          ><button v-if="rows.length" class="control" @click="choose('全部')">查看全部日期</button
          ><span v-else>请检查同步状态或查看权限</span>
        </section>
        <footer v-if="days.length">
          {{ dateText }} · {{ days.length }} 个记录日 ·
          {{ clean ? '平均值排除标记日' : '平均值包含全部日期' }} · 1 元 / 度
        </footer>
      </div>
    </main>
  </div>
</template>
