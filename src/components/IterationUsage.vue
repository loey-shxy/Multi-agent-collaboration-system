<script setup lang="ts">
import { ArrowDown } from '@element-plus/icons-vue'
import { ElIcon } from 'element-plus/es/components/icon/index'
import 'element-plus/es/components/icon/style/css'
import { computed } from 'vue'
import type { Run, Usage } from '../types'
import { usageTotals, fmt } from '../composables/runs'
import UsageTable from './UsageTable.vue'

const props = defineProps<{ run: Run; rows: Usage[] }>()
const info = computed(() => {
  const { run: a, rows } = props
  const t = usageTotals(rows)
  const mode = a.project.economy
    ? '节省模式'
    : a.project.economy === false || a.project.baseCommit
      ? '完整模式'
      : rows.length
        ? '完整模式（旧版）'
        : '模式未记录'
  const amount = t.measured
    ? fmt(t.inputs + t.outputs) + ' Token' + (t.measured < t.calls ? '（部分）' : '')
    : a.live
      ? '等待上报'
      : 'Token 未记录'

  return { mode, amount }
})
</script>
<template>
  <details class="tokens" :data-run="run.id">
    <summary>
      <span>{{ info.mode }}</span>
      <b>{{ info.amount }}</b>
      <small>
        岗位明细
        <ElIcon aria-hidden="true"><ArrowDown /></ElIcon>
      </small>
    </summary>
    <UsageTable v-if="rows.length" :rows="rows" />
    <div v-else class="empty">{{ run.live ? '等待本次迭代的岗位调用记录' : '本次迭代没有记录岗位用量' }}</div>
  </details>
</template>
