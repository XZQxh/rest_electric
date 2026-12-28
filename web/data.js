import { ref, shallowRef } from 'vue'
import { createClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_KEY
export const preview = import.meta.env.DEV && new URLSearchParams(location.search).has('preview')
const client =
  !preview && /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(url) && key?.startsWith('sb_publishable_')
    ? createClient(url, key, { auth: { persistSession: false, detectSessionInUrl: false } })
    : null

export function useReport() {
  const signed = ref(preview),
    busy = ref(false),
    loading = ref(false),
    error = ref(''),
    rows = shallowRef(null)
  const configured = !!client
  let version = 0,
    request
  function clear(message = '') {
    version++
    request?.abort()
    rows.value = null
    loading.value = false
    signed.value = false
    error.value = message
  }
  client?.auth.onAuthStateChange((event) => {
    if (event === 'SIGNED_OUT' && signed.value) clear('登录已失效，请重新登录')
  })
  async function logout() {
    if (preview) {
      location.assign(location.pathname)
      return
    }
    clear()
    busy.value = true
    try {
      await client.auth.signOut({ scope: 'local' })
    } finally {
      busy.value = false
    }
  }
  async function login(email, password) {
    if (!configured || busy.value) return
    busy.value = true
    error.value = ''
    try {
      const { error: authError } = await client.auth.signInWithPassword({ email, password })
      if (authError) throw Error()
      const role = await client.rpc('electric_role')
      if (role.error || role.data !== 'viewer') {
        await client.auth.signOut({ scope: 'local' })
        error.value = '无法验证查看权限，请检查网络及 viewer 授权'
        return
      }
      signed.value = true
      load()
    } catch {
      error.value = '登录失败，请检查邮箱、密码或网络连接'
    } finally {
      busy.value = false
    }
  }
  async function load() {
    if (!signed.value) return
    const id = ++version
    request?.abort()
    request = new AbortController()
    const controller = request
    const timer = setTimeout(() => controller.abort(), 30000)
    loading.value = true
    error.value = ''
    try {
      // One ordered snapshot covers both the live balance and historical filters.
      if (import.meta.env.DEV && preview) {
        const { fixture } = await import('./tests/fixture.js')
        if (id === version) rows.value = fixture()
        return
      }
      const result = await client
        .rpc('electric_report', {
          first_day: '1900-01-01',
          last_day: '2999-12-31',
          clean: false,
        })
        .abortSignal(controller.signal)
      if (id !== version) return
      if (result.status === 401 || result.status === 403) {
        clear('授权已失效，请重新登录')
        return
      }
      if (result.error || !result.data) throw Error()
      rows.value = result.data.days ?? []
    } catch {
      if (id === version)
        error.value = '查询失败，请检查网络及访问权限。' + (rows.value ? '当前保留上次结果。' : '')
    } finally {
      clearTimeout(timer)
      if (id === version) loading.value = false
    }
  }
  async function save(day, amount) {
    if (preview || !signed.value) throw Error()
    const q = client.from('electric_corrections')
    const { error: writeError } = await (amount == null
      ? q.delete().eq('day', day)
      : q.upsert({ day, amount }))
    if (writeError) throw writeError
    await load()
  }
  if (preview) load()
  return { configured, signed, busy, loading, error, rows, login, logout, load, save }
}
