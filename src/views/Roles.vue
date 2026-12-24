<script setup lang="ts">
import { computed } from 'vue'
import { ElButton } from 'element-plus/es/components/button/index'
import { useCompany } from '../stores/company'
import { useDialogs } from '../stores/dialogs'
import { date, clock, elapsed, color, person, route } from '../composables/runs'
import Avatar from '../components/Avatar.vue'
import StatusTag from '../components/StatusTag.vue'
import TimeValue from '../components/TimeValue.vue'
import Metric from '../components/Metric.vue'

const view = useCompany()
const dialogs = useDialogs()
const s = computed(() => view.current)
const reference = computed(() => (s.value.live ? s.value : view.runs.find((a) => a.passed) || s.value))
const rows = computed(() =>
  view.staff.map((p) => {
    const r = s.value.roles.find((x) => x.i === p.id)
    const recent = view.runs.find((a) => a.roles.some((x) => x.i === p.id && x.end))
    const when = recent?.roles.find((x) => x.i === p.id).end.at
    const link = s.value.live && r ? s.value : recent
    const active = s.value.live && r?.active
    const waiting = s.value.live && r && !r.ok
    return {
      p,
      r,
      active,
      waiting,
      link,
      when: when ? date(recent.id).slice(5, 10) + '　' + clock(when) : '—',
    }
  }),
)
</script>
<template>
  <div id="roles" class="stack">
    <div class="metrics">
      <Metric icon="roles" label="AI 岗位总数" :value="rows.length" color="#192940" />
      <Metric icon="live" label="工作中" :value="rows.filter((r) => r.active).length" color="var(--a)" />
      <Metric
        icon="history"
        label="空闲"
        :value="rows.filter((r) => !r.waiting).length"
        color="var(--green)"
      />
      <Metric
        icon="time"
        :label="s.live ? '当前任务计时' : '最近任务用时'"
        :value="s.total"
        timer
        color="#a25206"
      />
    </div>
    <section>
      <div class="heading">
        <h2>岗位状态</h2>
        <small class="push">
          {{
            s.live
              ? '等待中 ' + s.roles.filter((r) => !r.active && !r.ok).length + ' 个'
              : '当前无进行中的任务'
          }}
        </small>
        <ElButton :disabled="view.disabled" @click="dialogs.openProject()">项目自动配岗</ElButton>
        <ElButton class="primary" type="primary" @click="dialogs.edit()">＋ 新增岗位</ElButton>
      </div>
      <div class="table">
        <table>
          <thead>
            <tr>
              <th>AI 岗位</th>
              <th>状态</th>
              <th class="wide">岗位职责</th>
              <th class="opt">当前任务</th>
              <th class="wide">本轮计时</th>
              <th class="opt">最近交付</th>
              <th>沟通记录</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ p, r, active, waiting, link, when } in rows" :key="p.id">
              <td>
                <div class="person">
                  <Avatar :id="p.id" />
                  <div>
                    <b>{{ p.name }}</b>
                    <small class="model" :title="p.model">{{ p.model || 'Codex 默认模型' }}</small>
                  </div>
                </div>
              </td>
              <td>
                <span class="pill" :class="active ? 'go' : waiting ? '' : 'ok'">
                  <i class="dot" />
                  {{ active ? r.status : waiting ? '等待中' : '空闲' }}
                </span>
              </td>
              <td class="wide duties">{{ p.duty }}</td>
              <td class="opt duties">
                {{ s.live && r ? s.project.assignments?.find((a) => a.id === p.id)?.task || s.title : '—' }}
              </td>
              <td class="mono wide"><TimeValue :value="active ? r.tm : '—'" /></td>
              <td class="opt">{{ when }}</td>
              <td>
                <a v-if="link" :href="route(link) + '/' + p.id">查看沟通</a>
                <template v-else>—</template>
              </td>
              <td>
                <ElButton class="link" @click="dialogs.edit(p.id)">编辑</ElButton>
                <ElButton class="link remove" @click="dialogs.removeRole(p.id)">删除</ElButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <div class="lower">
      <section>
        <div class="heading">
          <h2>最近任务</h2>
          <a class="push" href="#history">查看历史 ›</a>
        </div>
        <a v-for="a in view.runs.slice(0, 4)" :key="a.id" class="item" :href="route(a)">
          <div class="row">
            <b>{{ a.title }}</b>
            <span class="push"><StatusTag :run="a" /></span>
          </div>
          <small>{{ date(a.id) }}　·　第 {{ a.cycle }} 轮</small>
        </a>
        <div class="empty" v-if="!view.runs.length">暂无任务</div>
      </section>
      <section>
        <div class="heading">
          <h2>岗位用时</h2>
          <small class="push">{{ reference.id ? reference.title : '' }}</small>
        </div>
        <div class="pad">
          <small>已交付轮次累计</small>
          <div class="segment">
            <i
              v-for="r in reference.roles.filter((x) => x.spent)"
              :key="r.i"
              :style="{ flex: r.spent, background: color(r.i) }"
            />
          </div>
          <div class="split">
            <div v-for="r in reference.roles" :key="r.i">
              <i class="dot" :style="{ color: color(r.i) }" />
              <span>{{ person(reference, r.i).name }}　</span>
              <time>{{ r.start && r.end ? elapsed(r.spent) : '—' }}</time>
            </div>
          </div>
          <p v-if="!reference.roles.some((r) => r.spent)" class="desc">暂无用时记录</p>
        </div>
      </section>
    </div>
  </div>
</template>
