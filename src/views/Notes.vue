<script setup lang="ts">
import { useCompany } from '../stores/company'
import StatusTag from '../components/StatusTag.vue'
import TimeValue from '../components/TimeValue.vue'
import { date, stamp, route, modes } from '../composables/runs'
import { computed } from 'vue'
import { ElButton } from 'element-plus/es/components/button/index'
import { useDialogs } from '../stores/dialogs'
import { useRoute } from 'vue-router'

const { newNote, removeDoc } = useDialogs()
const view = useCompany()
const page = useRoute()
const docs = computed(() => page.name === 'docs')
const company = computed(() => view.company)
const notes = computed(() =>
  company.value.notes.filter((n) => (docs.value ? n.kind !== 'message' : n.kind === 'message')),
)
</script>
<template>
  <div class="stack">
    <section>
      <div class="heading">
        <h2>{{ docs ? '共享知识与项目记忆' : '团队留言' }}</h2>
        <span class="push">
          <ElButton type="primary" class="primary" @click="newNote(docs ? 'doc' : 'message')">
            {{ docs ? '＋ 添加知识' : '发送消息' }}
          </ElButton>
        </span>
      </div>
      <div v-for="n in notes" :key="n.id" class="item">
        <div class="row actions">
          <b>{{ n.project || '公司共享' }}</b>
          <small>
            {{
              n.kind === 'memory'
                ? '自动归档'
                : n.target
                  ? view.staff.find((r) => r.id === n.target)?.name || '已删除岗位'
                  : '全体成员'
            }}
          </small>
          <time class="push">{{ stamp(n.at) }}</time>
          <ElButton v-if="n.kind === 'doc'" class="link remove" @click="removeDoc(n.id)">删除</ElButton>
        </div>
        <p class="desc">{{ n.body }}</p>
      </div>
      <div v-if="!notes.length" class="empty">暂无记录</div>
    </section>
    <section v-if="!docs">
      <div class="heading"><h2>项目沟通</h2></div>
      <a class="item" v-for="a in view.runs" :key="a.id" :href="route(a)">
        <div class="row">
          <b>{{ a.title }}</b>
          <span class="push"><StatusTag :run="a" /></span>
        </div>
        <small>
          {{ date(a.id) }}　·　{{ modes[a.project.mode] }}　·　
          <TimeValue :value="a.total" />
        </small>
      </a>
    </section>
  </div>
</template>
