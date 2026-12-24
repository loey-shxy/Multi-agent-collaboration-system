<script setup lang="ts">
import { useCompany } from '../stores/company'
import Avatar from '../components/Avatar.vue'
import TimeValue from '../components/TimeValue.vue'
import { date, person, route } from '../composables/runs'
import { computed } from 'vue'
import { ElSelect, ElOption } from 'element-plus/es/components/select/index'

const view = useCompany()
const current = computed(() => view.runs.find((a) => a.id === view.boardId) || view.current)
const columns = computed(() =>
  ['待处理', '进行中', '已完成'].map((title, k) => ({
    title,
    cards: current.value.roles.filter((r) => (r.ok ? 2 : r.active ? 1 : 0) === k),
  })),
)
</script>
<template>
  <div class="stack">
    <div class="row actions boardToolbar">
      <h2>任务分布</h2>
      <ElSelect
        :show-arrow="false"
        :offset="5"
        class="push boardSelect"
        id="boardSelect"
        aria-label="看板项目"
        :model-value="current.id"
        @change="view.boardId = $event"
      >
        <ElOption v-for="a in view.runs" :key="a.id" :value="a.id" :label="a.title + '　' + date(a.id)" />
      </ElSelect>
    </div>
    <div class="columns">
      <section v-for="col in columns" :key="col.title">
        <div class="heading">
          <h2>{{ col.title }}</h2>
          <span class="push">{{ col.cards.length }}</span>
        </div>
        <a v-for="r in col.cards" :key="r.i" class="item" :href="route(current) + '/' + r.i">
          <div class="row">
            <Avatar :id="r.i" />
            <b>{{ person(current, r.i).name }}</b>
          </div>
          <p class="desc">
            {{ current.project.assignments?.find((x) => x.id === r.i)?.task || person(current, r.i).duty }}
          </p>
          <small>
            {{ r.status }}　
            <TimeValue :value="r.tm" />
          </small>
        </a>
        <div v-if="!col.cards.length" class="empty">暂无任务</div>
      </section>
    </div>
  </div>
</template>
