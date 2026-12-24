<script setup lang="ts">
import { useCompany } from '../stores/company'
import Metric from '../components/Metric.vue'
import UsageTable from '../components/UsageTable.vue'
import { date, fmt, stamp } from '../composables/runs'
import { computed } from 'vue'
import { ElSelect, ElOption } from 'element-plus/es/components/select/index'

const view = useCompany()
const company = computed(() => view.company)
const t = computed(() => company.value.totals)
const ids = computed(() => [...new Set<string>(company.value.usage.map((r) => r.run))])
const usage = computed(() => company.value.usage.filter((r) => !view.usageRun || r.run === view.usageRun))
const title = (id: string) => view.runs.find((a) => a.id === id)?.title || id
</script>
<template>
  <div class="stack">
    <div class="metrics">
      <Metric icon="live" label="累计调用" :value="t.calls" color="var(--a)" />
      <Metric icon="docs" label="输入 Token" :value="fmt(t.inputs)" color="#192940" />
      <Metric icon="history" label="输出 Token" :value="fmt(t.outputs)" color="var(--green)" />
      <Metric
        icon="cost"
        label="已计价部分估算"
        :value="t.priced ? '¥' + t.cost.toFixed(3) : '未估算'"
        color="#a25206"
      />
    </div>
    <section>
      <div class="heading">
        <h2>岗位用量</h2>
        <span class="push">
          <ElSelect
            :show-arrow="false"
            :offset="5"
            id="usageRun"
            aria-label="按任务查看用量"
            class="usageSelect"
            v-model="view.usageRun"
            placeholder="全部任务"
          >
            <ElOption value="" label="全部任务" />
            <ElOption
              v-for="id in ids"
              :key="id"
              :value="id"
              :label="title(id) + ' ' + (id === '配岗分析' ? '' : date(id))"
            />
          </ElSelect>
        </span>
      </div>
      <UsageTable :rows="usage" />
    </section>
    <section>
      <div class="heading">
        <h2>调用明细 · 最近 500 次</h2>
        <span class="push"><a href="#settings">设置单价和上限 ›</a></span>
      </div>
      <p class="pad sub">
        今日调用 {{ company.today.calls }} / {{ company.settings.daily || '不限' }}。共
        {{ t.priced }} 次有估价。按 CLI 返回用量与调用时单价估算，含缓存输入，不代表实际账单。
      </p>
      <div class="table">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>项目 / 岗位</th>
              <th>模型</th>
              <th>输入</th>
              <th>输出</th>
              <th>估算费用</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, index) in company.calls" :key="index">
              <td>{{ stamp(r.at) }}</td>
              <td>
                {{ title(r.run) }}
                <br />
                <small>{{ r.role }}</small>
              </td>
              <td>{{ r.model }}</td>
              <td>{{ fmt(r.tokensIn) }}</td>
              <td>{{ fmt(r.tokensOut) }}</td>
              <td>{{ r.cost == null ? '—' : '¥' + r.cost.toFixed(4) }}</td>
              <td>{{ r.status }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
