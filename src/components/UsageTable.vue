<script setup lang="ts">
import { computed } from 'vue'
import type { Usage } from '../types'
import { usageTotals, fmt } from '../composables/runs'

const props = defineProps<{ rows: Usage[] }>()
const roles = computed(() => {
  const groups = new Map<string, Usage[]>()
  for (const r of props.rows) {
    if (!groups.has(r.role)) groups.set(r.role, [])
    groups.get(r.role).push(r)
  }
  return [...groups]
    .map(([name, list]) => ({ name, ...usageTotals(list) }))
    .sort((a, b) => b.inputs + b.outputs - a.inputs - a.outputs)
})
const total = computed(() => usageTotals(props.rows))
</script>
<template>
  <div class="table">
    <table class="usageTable">
      <thead>
        <tr>
          <th>岗位</th>
          <th>调用次数</th>
          <th>输入 Token</th>
          <th>输出 Token</th>
          <th>合计 Token</th>
        </tr>
      </thead>
      <component v-for="section in ['tbody', 'tfoot']" :key="section" :is="section">
        <tr v-for="r in section === 'tbody' ? roles : [{ name: '合计', ...total }]" :key="r.name">
          <td>{{ r.name }}</td>
          <td>{{ fmt(r.calls) }}</td>
          <td v-for="(n, i) in [r.inputs, r.outputs, r.inputs + r.outputs]" :key="i">
            {{ r.measured ? fmt(n) : '—' }}{{ r.measured && r.calls > r.measured ? ' *' : '' }}
          </td>
        </tr>
      </component>
    </table>
  </div>
  <p v-if="total.calls > total.measured" class="desc">
    有 {{ total.calls - total.measured }} 次调用尚无用量数据。* 表示仅统计已上报的部分。
  </p>
</template>
