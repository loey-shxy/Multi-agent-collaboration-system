<script setup lang="ts">
import { useCompany } from '../stores/company'
import Avatar from '../components/Avatar.vue'
import StatusTag from '../components/StatusTag.vue'
import TimeValue from '../components/TimeValue.vue'
import Download from '../components/Download.vue'
import Icon from '../components/Icon.vue'
import Metric from '../components/Metric.vue'
import TokenCharts from '../components/TokenCharts.vue'
import { date, fmt, person, route, modes, clock } from '../composables/runs'
import { computed } from 'vue'
import { ElButton } from 'element-plus/es/components/button/index'
import { useDialogs } from '../stores/dialogs'
import type { WorkEvent } from '../types'

const { newNote } = useDialogs()
const view = useCompany()
const s = computed(() => view.current)
const active = computed(() => s.value.roles.filter((r) => r.active))
const progress = computed(() =>
  s.value.roles.length ? Math.round((s.value.done * 100) / s.value.roles.length) : 0,
)
function activity(e: WorkEvent) {
  const data = typeof e.data === 'object' && !Array.isArray(e.data) ? e.data : {}
  const t =
    {
      task: e.data,
      start: '开始工作',
      output: data?.summary || '提交工作成果',
      check: data?.errors?.length ? '测试未通过' : '自动测试通过',
      testing: '正在检查交付内容',
      release: '已提交 Git 并打包',
      done: '完成交付',
      error: e.data,
      assignment: data?.task,
      dispatch: '正在分配任务',
      report: '模拟验证',
      review: '申请复核',
      reviewed: '复核意见',
      retry: '进入返修',
      staff: '调整团队成员',
    }[e.kind] || '更新协作记录'
  return t
}
</script>
<template>
  <div class="stack">
    <div class="metrics">
      <Metric icon="projects" label="项目总数" :value="view.groups.length" color="#5650e6" />
      <Metric icon="roles" label="工作中的岗位" :value="active.length" color="#2476dc" />
      <Metric icon="history" label="已完成任务" :value="view.counts.history" color="#079779" />
      <Metric icon="cost" label="今日调用" :value="fmt(view.company.today.calls)" color="#dc8214" />
    </div>
    <TokenCharts />
    <div class="homeGrid">
      <div class="stack">
        <section class="focusProject">
          <div class="projectArt" aria-hidden="true">
            <svg viewBox="0 0 300 224" fill="none">
              <defs>
                <linearGradient id="tile" x2="1" y2=".45">
                  <stop stop-color="#cccaff" />
                  <stop offset=".53" stop-color="#948aff" />
                  <stop offset="1" stop-color="#6555ed" />
                </linearGradient>
                <linearGradient id="edge">
                  <stop stop-color="#8873ff" />
                  <stop offset=".49" stop-color="#6c58f0" />
                  <stop offset="1" stop-color="#4831ce" />
                </linearGradient>
                <linearGradient id="glass" x2=".9" y2="1">
                  <stop stop-color="white" />
                  <stop offset="1" stop-color="#c7c7ff" />
                </linearGradient>
                <pattern id="mesh" width="42" height="22" patternUnits="userSpaceOnUse">
                  <path d="M0 11 21 0 42 11 21 22Z" stroke="#998ff4" stroke-width=".6" opacity=".26" />
                </pattern>
                <path
                  id="plate"
                  d="M81 88Q70 82 81 76L144 42Q154 37 164 42L227 76Q238 82 227 88L164 123Q154 128 144 123Z"
                />
              </defs>
              <path fill="url(#mesh)" d="M0 126 157 41 300 100V190L161 224Z" />
              <g stroke="#9287eb" stroke-dasharray="4 4">
                <path d="m9 149 61-33 91 49 110-59M44 81l119 63 77 41" />
              </g>
              <ellipse
                cx="156"
                cy="172"
                rx="73"
                ry="25"
                fill="#5535ec"
                opacity=".15"
                style="filter: blur(10px)"
              />
              <g transform="translate(0 57)">
                <use href="#plate" y="10" fill="#a59bf8" />
                <use href="#plate" fill="url(#glass)" stroke="white" stroke-width="2" />
              </g>
              <g transform="translate(0 29)">
                <use href="#plate" y="11" fill="url(#edge)" />
                <use href="#plate" fill="url(#tile)" stroke="#dbdcff" stroke-width="2" />
              </g>
              <use href="#plate" y="10" fill="url(#edge)" />
              <use href="#plate" fill="url(#tile)" stroke="#fff" stroke-width="2" />
              <g stroke="#fff" stroke-width="6" stroke-linejoin="round" stroke-linecap="round">
                <path d="m137 72-20 10 20 10m34-20 20 10-20 10m-11-26-12 32" />
              </g>
              <g fill="white" stroke="#9f94ff" stroke-width="2">
                <circle cx="44" cy="81" r="4" />
                <circle cx="271" cy="106" r="4" />
                <circle cx="240" cy="185" r="4" />
              </g>
              <path
                fill="#8276ee"
                d="m228 29 3 10 10 3-10 3-3 10-3-10-10-3 10-3zm-164 77 2 7 7 2-7 2-2 7-2-7-7-2 7-2z"
              />
            </svg>
          </div>
          <div class="focusText">
            <div class="row">
              <b>{{ s.live ? '当前项目' : '最近项目' }}</b>
              <StatusTag v-if="s.id" :run="s" />
            </div>
            <h3>{{ s.id ? s.title : '开始第一个项目' }}</h3>
            <p class="excerpt" :title="s.task?.data">
              {{ s.task?.data || '输入你的想法，交给 AI 团队协作开发。' }}
            </p>
            <div class="row">
              <small>岗位进度　{{ s.done }} / {{ s.roles.length }}</small>
              <b class="accent push">{{ progress }}%</b>
            </div>
            <div class="bar"><i :style="{ width: progress + '%' }"></i></div>
          </div>
          <div class="row actions">
            <template v-if="s.id">
              <a class="detailLink" :href="route(s)">任务详情 →</a>
              <Download :run="s" />
              <small>
                {{ s.live ? '已运行' : '用时' }}　
                <TimeValue :value="s.total" />
              </small>
            </template>
          </div>
        </section>
        <section>
          <div class="heading">
            <h2>最近任务</h2>
            <span class="push"><a href="#projects">全部项目 ›</a></span>
          </div>
          <a v-for="a in view.runs.slice(0, 5)" :key="a.id" class="taskEntry" :href="route(a)">
            <span class="taskGlyph" :class="a.project.mode">
              <Icon
                :name="a.project.mode === 'mini' ? 'projects' : a.project.mode === 'web' ? 'home' : 'board'"
              />
            </span>
            <div>
              <b>{{ a.title }}</b>
              <small>{{ a.task?.data || modes[a.project.mode] }}</small>
            </div>
            <StatusTag :run="a" />
            <time>{{ date(a.id).replace('  ', ' ').slice(5, 16) }}</time>
          </a>
          <div v-if="!view.runs.length" class="empty">暂无历史任务</div>
        </section>
      </div>
      <div class="stack">
        <section>
          <div class="heading">
            <h2>团队状态</h2>
            <span class="push"><a href="#roles">管理岗位 ›</a></span>
          </div>
          <div class="teamRows">
            <a v-for="r in view.staff" :key="r.id" href="#roles" class="row member">
              <Avatar :id="r.id" />
              <b>{{ r.name }}</b>
              <span class="push">
                <span
                  class="pill"
                  :class="
                    active.some((x) => x.i === r.id)
                      ? 'go'
                      : s.live && s.roles.some((x) => x.i === r.id && !x.ok)
                        ? ''
                        : 'ok'
                  "
                >
                  <i class="dot"></i>
                  {{
                    active.some((x) => x.i === r.id)
                      ? '工作中'
                      : s.live && s.roles.some((x) => x.i === r.id && !x.ok)
                        ? '等待中'
                        : '空闲'
                  }}
                </span>
              </span>
            </a>
          </div>
        </section>
        <section class="logPanel">
          <div class="heading">
            <h2>工作动态</h2>
            <span class="push"><ElButton class="link" @click="newNote('message')">团队留言 ›</ElButton></span>
          </div>
          <a class="item" v-for="(e, i) in s.events.slice(-6).reverse()" :key="i" :href="route(s)">
            <div class="row">
              <Avatar :id="e.role" />
              <b>{{ person(s, e.role)?.name || '系统' }}</b>
              <time class="push">{{ clock(e.at) }}</time>
            </div>
            <p class="excerpt">{{ activity(e) }}</p>
          </a>
          <div class="empty" v-if="!s.events.length">等待新任务</div>
        </section>
      </div>
    </div>
  </div>
</template>
