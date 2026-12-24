<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElButton } from 'element-plus/es/components/button/index'
import { ElInput } from 'element-plus/es/components/input/index'
import { useCompany } from '../stores/company'
import { useDialogs } from '../stores/dialogs'
import { pages, labels, paths } from '../router/navigation'
import Icon from '../components/Icon.vue'
import Dialogs from '../components/Dialogs.vue'
import { ElMessage } from 'element-plus/es/components/message/index'

let reporting = false
function invalid(event: Event) {
  if (reporting) return
  reporting = true
  const field = event.target as HTMLInputElement
  queueMicrotask(() => {
    reporting = false
    field.focus()
    const label =
      field.labels?.[0]?.firstChild?.textContent?.trim() || field.getAttribute('aria-label') || '此项'
    ElMessage.error(field.validity.valueMissing ? '请填写' + label : label + ' · ' + field.validationMessage)
  })
}
const view = useCompany()
const dialogs = useDialogs()
const { forms } = dialogs
const route = useRoute()
const page = computed(() => String(route.name))
const today = computed(() =>
  new Date(view.now * 1000).toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  }),
)
const main = ref<HTMLElement>()
const media = matchMedia('(max-width:760px)')
const mobile = ref(media.matches)
const drawer = ref(false)
const saved = localStorage.getItem('navCollapsed')
const compact = ref(saved === null ? innerWidth < 1200 : saved === 'true')
function toggleNav() {
  if (mobile.value) drawer.value = !drawer.value
  else {
    compact.value = !compact.value
    localStorage.setItem('navCollapsed', String(compact.value))
  }
}
function resize() {
  mobile.value = media.matches
  drawer.value = false
}
async function fullscreen() {
  try {
    await (document.fullscreenElement
      ? document.exitFullscreen()
      : document.documentElement.requestFullscreen())
  } catch {
    throw Error('无法切换全屏，请检查浏览器权限')
  }
}
function shortcut(e: KeyboardEvent) {
  if (e.key === 'Escape') drawer.value = false
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    dialogs.findTask()
  }
}
onMounted(() => {
  media.addEventListener('change', resize)
  window.addEventListener('keydown', shortcut)
})
onBeforeUnmount(() => {
  media.removeEventListener('change', resize)
  window.removeEventListener('keydown', shortcut)
})
watch(
  () => route.fullPath,
  () => {
    drawer.value = false
    main.value?.scrollTo(0, 0)
    window.scrollTo(0, 0)
  },
  { flush: 'post' },
)
</script>
<template>
  <div class="workspace" @invalid.capture.prevent="invalid" :class="{ compact, drawer }">
    <div id="shade" @click="toggleNav()" :hidden="!drawer"></div>
    <aside id="sidebar" @click="drawer = false">
      <a href="#home" class="brand" aria-label="AI Company 工作台">
        <svg viewBox="0 0 36 36">
          <defs>
            <linearGradient id="brandFill" x2="1" y2="1">
              <stop stop-color="#8172ff" />
              <stop offset="1" stop-color="#4532d9" />
            </linearGradient>
          </defs>
          <rect width="36" height="36" rx="11" fill="url(#brandFill)" />
          <path d="M7 15l11-6 11 6-11 6Z" fill="white" />
          <path
            d="M8 20l10 5 10-5M8 24l10 5 10-5"
            fill="none"
            stroke="white"
            stroke-width="2"
            stroke-linejoin="round"
            opacity=".8"
          />
        </svg>
        <span>AI Company</span>
      </a>
      <nav id="nav" aria-label="主导航">
        <template v-for="(name, p) in pages" :key="p">
          <div v-if="labels[p]" class="navLabel">{{ labels[p] }}</div>
          <a
            :title="name"
            :aria-label="name"
            :aria-current="page === p ? 'page' : undefined"
            :href="'#' + p"
            :class="{ active: page === p }"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <path :d="paths[p]" />
            </svg>
            <span>{{ name }}</span>
            <b v-if="p in view.counts">{{ view.counts[p] }}</b>
          </a>
        </template>
      </nav>
      <footer>
        <span class="profileMark">AI</span>
        <div>
          <b>本地工作区</b>
          <br />
          <small id="status" :class="{ off: view.online === false }">
            <i class="dot" v-if="view.online" />
            <span>{{ view.online ? '实时连接' : view.online === false ? '连接中断' : '连接中' }}</span>
          </small>
        </div>
      </footer>
    </aside>
    <main ref="main">
      <header>
        <button
          id="collapse"
          :aria-expanded="mobile ? drawer : !compact"
          class="bare"
          aria-controls="sidebar"
          aria-label="切换导航"
          @click="toggleNav()"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="3" y="4" width="18" height="16" rx="3" />
            <path d="M9 4v16" />
          </svg>
        </button>
        <a class="crumb" href="#home">研发中心</a>
        <span class="crumb">/</span>
        <h1 id="title">{{ pages[page] }}</h1>
        <button id="finder" class="push" @click="dialogs.findTask()" aria-label="搜索项目和任务">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="10" cy="10" r="7" />
            <path d="m15 15 6 6" />
          </svg>
          <span>搜索项目、任务</span>
          <kbd>Ctrl K</kbd>
        </button>
        <time id="now" hidden></time>
        <a class="bare" id="inbox" title="内部消息" href="#messages" aria-label="内部消息">
          <Icon name="messages" />
        </a>
        <button id="full" class="bare" title="切换全屏" aria-label="切换全屏" @click="fullscreen">
          <Icon name="full" />
        </button>
        <ElButton
          type="primary"
          class="primary"
          id="new"
          :disabled="view.disabled"
          @click="dialogs.openProject()"
        >
          ＋ 新建任务
        </ElButton>
      </header>
      <article>
        <div id="intro" v-if="page === 'home' && view.current">
          <h2>工作概览</h2>
          <span id="today">{{ today }}</span>
        </div>
        <form
          id="command"
          class="command"
          v-if="page === 'home' && view.current && !view.latest.busy"
          @submit.prevent="dialogs.openProject(forms.brief)"
          style="margin-bottom: 18px"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M4 5l7 7-7 7M12 19h9" />
          </svg>
          <ElInput
            v-model="forms.brief"
            id="brief"
            maxlength="1000"
            required
            placeholder="向团队下达指令，描述你想开发的项目…"
            aria-label="项目指令"
          />
          <button class="primary">配置任务 →</button>
        </form>

        <RouterView v-if="view.current" />
        <div v-else id="desk" class="stack">
          <section class="empty" v-if="view.online === false">
            <h2>暂时无法连接本地服务</h2>
            <p>正在自动重试，请确认后台服务已启动。</p>
            <ElButton @click="view.poll">重新连接</ElButton>
          </section>
          <div v-else class="loading" role="status">正在读取工作区…</div>
        </div>
      </article>
    </main>
    <Dialogs />
  </div>
</template>
