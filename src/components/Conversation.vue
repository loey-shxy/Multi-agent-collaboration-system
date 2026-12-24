<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { ElSelect, ElOption } from 'element-plus/es/components/select/index'
import { useRoute } from 'vue-router'
import type { Run } from '../types'
import { describeEvent } from '../composables/messages'
import { person, clock, stamp } from '../composables/runs'
import Avatar from './Avatar.vue'

const props = defineProps<{ run: Run }>()
const page = useRoute()
const filter = ref(0)
const log = ref<HTMLElement>()
const unseen = ref(0)
watch(
  () => [page.fullPath, props.run.id].join('|'),
  () => {
    const wanted = Number(page.params.role)
    filter.value = person(props.run, wanted) ? wanted : 0
  },
  { immediate: true },
)
const messages = computed(() => props.run.events.map((e, k) => describeEvent(props.run, e, k)))
const rows = computed(() =>
  messages.value.filter(
    ({ e, to }) => !filter.value || e.role === filter.value || to === person(props.run, filter.value)?.name,
  ),
)
function atLatest() {
  const el = log.value
  return !el || el.scrollHeight - el.clientHeight - el.scrollTop < 28
}
function jump() {
  log.value.scrollTop = log.value.scrollHeight
  unseen.value = 0
}
function onScroll() {
  if (atLatest()) unseen.value = 0
}
watch(
  [() => props.run.id, filter, () => rows.value.length],
  async ([id, role, n], [prev, old, count]) => {
    const reset = id !== prev || role !== old || !count || count > n
    // 在 Vue 更新列表前判断用户是否正在阅读旧消息。
    const follow = reset ? props.run.live : atLatest()
    await nextTick()
    if (!log.value) return
    if (follow) jump()
    else if (reset) {
      unseen.value = 0
      log.value.scrollTop = 0
    } else unseen.value += n - count
  },
  { immediate: true },
)
</script>
<template>
  <section class="conversation">
    <div class="heading">
      <h2 id="channel">{{ run.live ? '实时沟通' : '历史沟通' }}</h2>
      <small id="count">{{ rows.length }} 条</small>
      <ElSelect
        :show-arrow="false"
        :offset="5"
        id="filter"
        class="push compactSelect"
        v-model="filter"
        aria-label="筛选沟通记录"
      >
        <ElOption label="全部岗位" :value="0" />
        <ElOption v-for="r in run.project.roles" :key="r.id" :label="r.name" :value="r.id" />
      </ElSelect>
    </div>
    <div
      ref="log"
      @scroll="onScroll"
      id="log"
      role="log"
      aria-labelledby="channel"
      aria-live="off"
      tabindex="0"
    >
      <div v-if="!rows.length" class="empty">暂无记录</div>
      <div
        v-for="{ e, k, d, event, issue, symbol, title, from, to, text, label, info } in rows"
        :key="run.id + '-' + k"
        class="flow"
        :class="[event ? 'event' : 'speech', { issue, done: e.kind === 'done' }]"
        :data-index="k"
      >
        <span v-if="event" class="eventNode" aria-hidden="true">
          <svg
            v-if="symbol"
            viewBox="0 0 24 24"
            stroke="currentColor"
            fill="none"
            stroke-width="2"
            stroke-linecap="round"
          >
            <circle cx="12" cy="12" r="10" />
            <path :d="symbol" />
          </svg>
        </span>
        <Avatar v-else :id="e.role" />
        <div class="flowBody">
          <div class="flowMeta">
            <b>{{ event ? title : from }}</b>
            <span class="toRole" v-if="to && (!event || e.kind === 'retry')">→ {{ to }}</span>
            <small v-if="!event">{{ label }}</small>
            <time :title="stamp(e.at)">{{ clock(e.at) }}</time>
          </div>
          <p v-if="event && info" class="eventText">{{ info }}</p>
          <div :class="event ? 'eventDetails' : ['bubble', { request: e.kind === 'task' }]">
            <template v-if="!event">
              <template v-if="e.kind === 'assignment'">
                <b>{{ d.task }}</b>
                <div class="assignmentGrid">
                  <span>交付物</span>
                  <span>{{ d.deliverable }}</span>
                  <span>验收标准</span>
                  <span>{{ d.acceptance }}</span>
                </div>
              </template>
              <template v-else-if="e.kind === 'output' && run.project.mode !== 'race' && d.handoff">
                <p v-if="d.summary">{{ d.summary }}</p>
                <p class="handoff">
                  <b>交接</b>
                  <span>{{ d.handoff }}</span>
                </p>
              </template>
              <p v-else>{{ text }}</p>
            </template>
            <details v-if="e.data && typeof e.data === 'object'" :id="'msg' + k">
              <summary>查看原始记录</summary>
              <pre>{{ JSON.stringify(e.data, null, 2) }}</pre>
            </details>
          </div>
        </div>
      </div>
    </div>
    <button id="jumpLatest" aria-live="polite" :hidden="!unseen" @click="jump">
      {{ unseen }} 条新消息 ↓
    </button>
  </section>
</template>
