import { defineStore } from 'pinia'
import { ref, computed, shallowRef } from 'vue'
import { snapshot, updateCompany, updateRoles } from '../api'
import type { Snapshot } from '../types'
import { describe } from '../composables/runs'
import { ElMessage } from 'element-plus/es/components/message/index'

export const useCompany = defineStore('company', () => {
  const latest = shallowRef<Snapshot>()
  const runs = shallowRef<ReturnType<typeof describe>[]>([])
  const current = computed(() => runs.value[0] || (latest.value && describe(latest.value)))
  const company = computed(() => latest.value?.company)
  const staff = computed(() => latest.value?.staff || [])
  const pending = ref('')
  const online = ref<boolean | null>(null)
  const disabled = computed(() => !online.value || !!pending.value || latest.value.busy)
  const groups = computed(() => [...new Set(runs.value.map((a) => a.project.project || a.title))])
  const counts = computed<Record<string, number>>(() => ({
    roles: staff.value.length,
    history: runs.value.filter((a) => a.passed).length,
    live: Number(!!current.value?.live),
  }))
  const now = ref(Date.now() / 1000)
  const coverVersions = ref<Record<string, number>>({})
  const chartDays = ref(7)
  const boardId = ref('')
  const usageRun = ref('')
  // 当前轮次每秒更新，历史快照按任务编号缓存。
  const archive = new Map<string, Snapshot>()
  let serial = 0,
    previous = '',
    controller: AbortController
  async function poll() {
    const request = ++serial
    controller?.abort()
    controller = new AbortController()
    const signal = controller.signal
    try {
      const next = await snapshot('', signal)
      if (!next.company && location.port === '8765') {
        location.replace('http://127.0.0.1:8766/' + location.hash)
        return
      }
      for (const id of next.runs.slice(1)) {
        if (!archive.has(id)) archive.set(id, await snapshot(id, signal))
      }
      if (request !== serial) return
      const key = JSON.stringify(next)
      if (latest.value && !online.value) ElMessage.success('已恢复实时连接')
      online.value = true
      if (pending.value === next.id) pending.value = ''
      if (key === previous) return
      const last = next.events.at(-1)
      if (latest.value?.id === next.id && latest.value.events.length !== next.events.length) {
        if (last?.kind === 'done') ElMessage.success('任务已完成，可查看交付结果')
        if (last?.kind === 'error') ElMessage.error('任务中止 · ' + last.data)
      }
      const history = [next, ...next.runs.slice(1).map((id) => archive.get(id))]
        .filter((a) => a?.events.length)
        .map(describe)
      latest.value = next
      runs.value = history
      previous = key
    } catch {
      if (request !== serial) return
      if (online.value) ElMessage.error('后台连接中断，正在自动重试')
      online.value = false
    }
  }
  function start() {
    let stopped = false,
      timeout: number
    async function refresh() {
      await poll()
      if (!stopped) timeout = window.setTimeout(refresh, 1000)
    }
    const timer = window.setInterval(() => {
      if (online.value) now.value = Date.now() / 1000
    }, 500)
    refresh()
    return () => {
      stopped = true
      serial++
      controller?.abort()
      clearTimeout(timeout)
      clearInterval(timer)
    }
  }
  async function change(payload: object) {
    const result = await updateRoles(payload)
    await poll()
    return result
  }
  async function save(payload: object, success: string) {
    await updateCompany(payload)
    ElMessage.success(success)
    await poll()
  }
  return {
    start,
    poll,
    change,
    save,
    latest,
    company,
    runs,
    staff,
    current,
    counts,
    pending,
    online,
    groups,
    disabled,
    now,
    coverVersions,
    chartDays,
    boardId,
    usageRun,
  }
})
