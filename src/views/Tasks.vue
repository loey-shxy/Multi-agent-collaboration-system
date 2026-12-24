<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useCompany } from '../stores/company'
import { date, route, delivered, person } from '../composables/runs'
import Conversation from '../components/Conversation.vue'
import Avatar from '../components/Avatar.vue'
import StatusTag from '../components/StatusTag.vue'
import Download from '../components/Download.vue'
import TimeValue from '../components/TimeValue.vue'

const view = useCompany()
const page = useRoute()
const live = computed(() => page.name === 'live')
const groups = computed(() =>
  ['已完成', '已中止']
    .map((title, j) => ({ title, items: view.runs.filter((a) => !a.live && !!a.passed === !j) }))
    .filter((g) => g.items.length),
)
const s = computed(() =>
  live.value
    ? view.current.live
      ? view.current
      : null
    : view.runs.find((a) => a.id === page.params.id && !a.live) || groups.value[0]?.items[0],
)
const percent = computed(() =>
  s.value?.roles.length ? Math.round((100 * s.value.done) / s.value.roles.length) : 0,
)
</script>
<template>
  <div id="tasks" :class="{ history: !live }">
    <section id="list" v-if="!live">
      <template v-for="g in groups" :key="g.title">
        <div class="heading">
          <h2>{{ g.title }}</h2>
          <small>{{ g.items.length }} 项</small>
        </div>
        <a class="item" v-for="a in g.items" :key="a.id" :href="route(a)" :class="{ active: s === a }">
          <b>{{ a.title }}</b>
          <small>{{ date(a.id) }}</small>
        </a>
      </template>
      <div class="empty" v-if="!groups.length">暂无历史任务</div>
    </section>
    <div class="stack">
      <div id="summary">
        <section class="empty" v-if="!s">
          <h2>{{ live ? (view.pending ? '团队启动中' : '暂无进行中的任务') : '暂无任务记录' }}</h2>
          {{ view.pending ? '正在等待项目经理接收任务' : '点击右上角「新建任务」启动 AI 团队 协作。' }}
          <br />
          <a v-if="live && view.runs.length" href="#history">查看历史沟通 ›</a>
        </section>
        <section v-else class="pad">
          <div class="row topline">
            <h3>{{ s.title }}</h3>
            <StatusTag :run="s" />
            <span class="push sub">{{ live ? '任务计时' : '任务用时' }}</span>
            <span class="timer"><TimeValue :value="s.total" /></span>
          </div>
          <small>
            {{ date(s.id) }}　·　第 {{ s.cycle }} 轮　·　{{
              s.legacy ? '旧版归档，时间来自交付文件' : '本地任务'
            }}
          </small>
          <p class="desc">{{ s.task?.data }}</p>
          <div class="row actions">
            <Download :run="s" />
            <small>
              {{ delivered(s)?.commit.slice(0, 10) || (s.last.kind === 'testing' ? '源码检查中' : '') }}
            </small>
          </div>
          <div class="row">
            岗位进度 {{ s.done }} / {{ s.roles.length }}
            <b class="push accent">{{ percent }}%</b>
          </div>
          <div class="bar"><i :style="{ width: percent + '%' }" /></div>
        </section>
      </div>
      <div v-if="s" id="detail" class="detail" :key="s.id">
        <Conversation :run="s" />
        <section class="progress">
          <div class="heading">
            <h2>岗位进度</h2>
            <small id="round" class="push">第 {{ s.cycle }} 轮</small>
          </div>
          <div id="steps">
            <div class="step" v-for="r in s.roles" :key="r.i">
              <div class="row">
                <Avatar :id="r.i" />
                <b>{{ person(s, r.i).name }}</b>
                <span class="push">
                  <span class="pill" :class="r.active ? 'go' : r.ok ? 'ok' : ''">
                    <i class="dot" />
                    {{ r.status }}
                  </span>
                </span>
              </div>
              <small style="margin-top: 8px">
                <span>
                  {{ s.project.assignments?.find((a) => a.id === r.i)?.task || person(s, r.i).duty }}　
                </span>
                <TimeValue :value="r.tm" />
              </small>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
