<script setup lang="ts">
import { useCompany } from '../stores/company'
import { ElForm } from 'element-plus/es/components/form/index'
import { reactive } from 'vue'
import { ElInput } from 'element-plus/es/components/input/index'
import { ElButton } from 'element-plus/es/components/button/index'
import { ElSelect, ElOption } from 'element-plus/es/components/select/index'

const view = useCompany()
const settings = reactive<Record<string, string | number>>({
  ...view.company.settings,
  economy: view.company.settings.economy ? '1' : '0',
})
const settingNames = {
  parallel: '并行岗位上限（1–8）',
  limit: '单次任务调用上限',
  daily: '每天调用上限',
  inputPrice: '输入单价（元 / 百万 Token）',
  outputPrice: '输出单价（元 / 百万 Token）',
}
</script>
<template>
  <section>
    <div class="heading"><h2>执行与预算</h2></div>
    <ElForm
      class="pad"
      id="settingsForm"
      @submit.prevent="view.save({ ...settings, kind: 'settings' }, '系统设置已保存')"
    >
      <label>
        <b>Token 使用策略</b>
        <ElSelect :show-arrow="false" :offset="5" aria-label="Token 使用策略" v-model="settings.economy">
          <ElOption label="节省模式（推荐）" value="1" />
          <ElOption label="完整模式" value="0" />
        </ElSelect>
      </label>
      <p class="desc">
        节省模式精简内置岗位指引和共享资料，减少重复派单。自定义提示词、当前需求、代码和验收标准保留。保存后对新任务生效。完整模式会基于同名单页应用的最新版本做局部修改，也可在项目管理中单次使用「完整模式优化」。
      </p>
      <div class="split">
        <label v-for="(label, k) in settingNames" :key="k">
          {{ label }}
          <ElInput
            :name="k"
            type="number"
            :min="k === 'parallel' ? 1 : 0"
            :max="k === 'parallel' ? 8 : 10000000"
            :step="k.includes('Price') ? 'any' : 1"
            v-model="settings[k]"
            required
          />
        </label>
      </div>
      <p class="desc">
        并发只用于同一项目中相互独立的岗位。调用上限填 0 表示不限，达到上限后停止新调用。两项单价均为 0
        时关闭估价。单价变更仅影响后续调用。
      </p>
      <ElButton type="primary" class="primary" native-type="submit">保存设置</ElButton>
    </ElForm>
  </section>
</template>
