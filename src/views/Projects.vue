<script setup lang="ts">
import { useCompany } from '../stores/company'
import ProjectCover from '../components/ProjectCover.vue'
import StatusTag from '../components/StatusTag.vue'
import Download from '../components/Download.vue'
import IterationUsage from '../components/IterationUsage.vue'
import { date, fmt, route, modes, usageTotals, delivered } from '../composables/runs'
import { computed, ref, reactive } from 'vue'
import { ElInput } from 'element-plus/es/components/input/index'
import { ElButton } from 'element-plus/es/components/button/index'
import { useDialogs } from '../stores/dialogs'
import type { Run, Usage } from '../types'

const { iterate } = useDialogs()
const view = useCompany()
const query = ref('')
const expanded = reactive(new Set<string>())
const toggle = (name: string) => (expanded.has(name) ? expanded.delete(name) : expanded.add(name))
const usage = computed(() => {
  const byRun = new Map<string, Usage[]>()
  for (const row of view.company.usage || []) {
    if (!byRun.has(row.run)) byRun.set(row.run, [])
    byRun.get(row.run).push(row)
  }
  return byRun
})
const rows = (a: Run) => usage.value.get(a.id) || []
const projects = computed(() => {
  const groups = new Map<string, Run[]>()
  for (const a of view.runs) {
    const name = a.project.project || a.title
    if (!groups.has(name)) groups.set(name, [])
    groups.get(name).push(a)
  }
  return [...groups].map(([name, versions]) => {
    const t = usageTotals(versions.flatMap(rows))
    const partial = t.measured < t.calls || versions.some((v) => !rows(v).length)
    const total = t.measured ? fmt(t.inputs + t.outputs) + (partial ? '（部分）' : '') : '—'
    return { name, versions, total, a: versions[0], last: versions.find(delivered) }
  })
})
const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  return projects.value.filter(
    (p) =>
      p.name.toLowerCase().includes(q) ||
      p.versions.some((v) =>
        String(v.task?.data || '')
          .toLowerCase()
          .includes(q),
      ),
  )
})
</script>
<template>
  <section>
    <div class="heading projectBar">
      <h2>项目列表</h2>
      <small id="projectCount">
        {{ query.trim() ? '匹配 ' + filtered.length + ' / ' : '共 ' }}{{ projects.length }} 个项目
      </small>
      <ElInput
        clearable
        class="projectSearch"
        id="projectSearch"
        v-model="query"
        type="search"
        placeholder="搜索项目名称或历史需求"
        aria-label="搜索项目名称或历史需求"
      />
    </div>
    <table class="projectGrid">
      <thead>
        <tr>
          <th>项目名称</th>
          <th>最新状态</th>
          <th>迭代数</th>
          <th>最近迭代</th>
          <th>累计 Token</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody id="projectRows">
        <template v-for="{ name, versions, a, total, last } in filtered" :key="name">
          <tr class="projectRow" :class="{ active: expanded.has(name) }" @click="toggle(name)">
            <td>
              <div class="projectIdentity">
                <ProjectCover :versions="versions" :name="name" />
                <button
                  class="projectToggle"
                  :aria-expanded="expanded.has(name)"
                  :aria-controls="'versions-' + a.id"
                >
                  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
                    <path
                      d="m6 3 5 5-5 5"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="1.7"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                  {{ name }}
                </button>
              </div>
            </td>
            <td><StatusTag :run="a" /></td>
            <td>{{ versions.length }}</td>
            <td>
              <time>{{ date(a.id) }}</time>
            </td>
            <td>{{ total }}</td>
            <td>
              <div class="projectActions" @click.stop>
                <ElButton
                  v-if="last?.project.mode === 'web'"
                  class="primary"
                  @click="iterate(last.id, true)"
                  :disabled="view.disabled"
                >
                  完整模式优化
                </ElButton>
                <ElButton @click="iterate(a.id)" :disabled="view.disabled">＋ 新迭代</ElButton>
              </div>
            </td>
          </tr>
          <tr class="projectHistory" :id="'versions-' + a.id" :hidden="!expanded.has(name)">
            <td colspan="6">
              <template v-if="expanded.has(name)">
                <div v-for="(v, i) in versions" :key="v.id" class="versionLine">
                  <div class="row actions">
                    <b>第 {{ versions.length - i }} 次</b>
                    <time>{{ date(v.id) }}</time>
                    <small>{{ modes[v.project.mode] }}</small>
                    <StatusTag :run="v" />
                    <a class="push" :href="route(v)">详情与沟通记录</a>
                    <Download :run="v" />
                  </div>
                  <p class="desc">{{ v.task?.data || v.title }}</p>
                  <IterationUsage :run="v" :rows="rows(v)" />
                  <details v-if="delivered(v)" class="versionFiles" :id="'files-' + v.id">
                    <summary>
                      交付文件（{{ delivered(v).files.length }}）　Git {{ delivered(v).commit.slice(0, 10)
                      }}{{
                        v.project.baseCommit ? '　基于 ' + v.project.baseCommit.slice(0, 10) + ' 优化' : ''
                      }}
                    </summary>
                    <div>{{ delivered(v).files.join('\n') }}</div>
                  </details>
                </div>
              </template>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <div class="empty" id="noProjects" :hidden="!!filtered.length">
      {{ query.trim() ? '没有匹配的项目或需求' : '新建任务后会自动建立项目' }}
    </div>
  </section>
</template>
