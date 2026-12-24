<script setup lang="ts">
import ProjectNameInput from './ProjectNameInput.vue'
import { ElButton } from 'element-plus/es/components/button/index'
import { ElCheckbox, ElCheckboxGroup } from 'element-plus/es/components/checkbox/index'
import { ElForm } from 'element-plus/es/components/form/index'
import { ElInput } from 'element-plus/es/components/input/index'
import { ElSelect, ElOption } from 'element-plus/es/components/select/index'
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus/es/components/message/index'
import Modal from './Modal.vue'
import { useCompany } from '../stores/company'
import { useDialogs } from '../stores/dialogs'
import { date, route, modes } from '../composables/runs'

const view = useCompany()
const dialogs = useDialogs()
const { forms } = dialogs
const taskInput = ref<InstanceType<typeof ElInput>>()
const queryInput = ref<InstanceType<typeof ElInput>>()
const hits = computed(() =>
  view.runs.filter((a) =>
    [a.title, a.project.project, a.task?.data, date(a.id)]
      .join(' ')
      .toLowerCase()
      .includes(forms.query.trim().toLowerCase()),
  ),
)
function analyze() {
  if (!forms.task.trim()) taskInput.value?.focus()
  return dialogs.analyze()
}
async function importText(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files[0]
  if (!file) return
  try {
    if (file.size > 24000) throw Error('文件过大，请导入 6000 字以内的 UTF-8 文本')
    const text = await file.text()
    if (text.length > 6000) throw Error('导入内容不能超过 6000 字')
    forms.noteText = text
    ElMessage.success('已导入文本，提交后保存')
  } catch (error) {
    input.value = ''
    throw error
  }
}
</script>
<template>
  <Modal name="quickSearch" title="搜索项目与任务" @opened="queryInput?.focus()">
    <div class="dialogBody">
      <ElInput
        v-model="forms.query"
        id="query"
        ref="queryInput"
        type="search"
        placeholder="输入项目名、需求或日期"
        aria-label="搜索关键词"
      />
      <div id="hits">
        <a v-for="a in hits" :key="a.id" :href="route(a)" class="item" @click="dialogs.close">
          <b>{{ a.title }}</b>
          <small>{{ date(a.id) }} · {{ modes[a.project.mode] }}</small>
          <p class="excerpt">{{ a.task?.data }}</p>
        </a>
        <div v-if="!hits.length" class="empty">没有匹配的项目或任务</div>
      </div>
    </div>
    <div class="dialogFooter row">
      <ElButton class="push" @click="dialogs.close()">关闭</ElButton>
    </div>
  </Modal>
  <Modal name="noteDialog" :title="forms.kind === 'doc' ? '写入共享知识' : '发送团队消息'">
    <ElForm id="noteForm" @submit.prevent="dialogs.saveNote">
      <div class="dialogBody">
        <label>
          所属项目
          <ProjectNameInput
            v-model="forms.noteProject"
            id="noteProject"
            maxlength="60"
            placeholder="留空供全公司使用"
          />
        </label>
        <label>
          接收岗位
          <ElSelect
            :show-arrow="false"
            :offset="5"
            id="receiver"
            v-model="forms.receiver"
            aria-label="接收岗位"
          >
            <ElOption label="全体成员" :value="0" />
            <ElOption v-for="r in forms.staff" :key="r.id" :label="r.name" :value="r.id" />
          </ElSelect>
        </label>
        <label id="attach" v-if="forms.kind === 'doc'">
          导入文本文件
          <input type="file" id="importText" @change="importText" accept=".txt,.md,.json,.csv" />
        </label>
        <label>
          内容
          <ElInput
            type="textarea"
            v-model="forms.noteText"
            required
            id="noteText"
            :rows="7"
            maxlength="6000"
          />
        </label>
        <small>后续模型调用会读取匹配的近期消息和知识。请勿填写密钥或敏感数据。</small>
      </div>
      <div class="dialogFooter">
        <div class="row">
          <ElButton class="push" native-type="button" @click="dialogs.close()">取消</ElButton>
          <ElButton type="primary" class="primary" native-type="submit">提交</ElButton>
        </div>
      </div>
    </ElForm>
  </Modal>
  <Modal name="editor" :title="forms.editing ? '编辑岗位' : '新增岗位'">
    <ElForm id="profile" @submit.prevent="dialogs.saveRole">
      <div class="dialogBody">
        <label>
          岗位名称
          <ElInput
            v-model="forms.roleName"
            id="roleName"
            required
            maxlength="32"
            placeholder="例如　场景设计师"
          />
        </label>
        <label>
          模型 ID
          <ElInput v-model="forms.model" id="model" maxlength="100" placeholder="留空使用 Codex 默认模型" />
        </label>
        <small>岗位可用于所有项目。模型、职责和提示词的修改从下次任务开始生效。</small>
        <label>
          工作职责
          <ElInput
            type="textarea"
            v-model="forms.duty"
            id="duty"
            maxlength="500"
            required
            :rows="2"
            placeholder="负责哪些工作，需要交付什么"
          />
        </label>
        <label>
          提示词
          <ElInput
            type="textarea"
            v-model="forms.promptText"
            :required="!!forms.editing"
            id="promptText"
            maxlength="4000"
            :rows="9"
            placeholder="新增岗位时留空，系统将根据名称和职责生成专业提示词"
          />
        </label>
      </div>
      <div class="dialogFooter">
        <div class="row">
          <ElButton native-type="button" class="push" @click="dialogs.close()">取消</ElButton>
          <ElButton type="primary" class="primary" native-type="submit">保存岗位</ElButton>
        </div>
      </div>
    </ElForm>
  </Modal>
  <Modal
    name="form"
    :title="dialogs.iteration ? '项目新迭代' : '新建项目任务'"
    @opened="dialogs.iteration && taskInput?.focus()"
  >
    <ElForm :disabled="forms.matching" @submit.prevent>
      <div class="dialogBody">
        <p id="baseHint" class="desc" v-if="dialogs.baseCommit">
          基于 Git {{ dialogs.baseCommit.slice(0, 10) }} 仅修改必要代码。
        </p>
        <label>
          项目名称
          <ProjectNameInput
            v-model="forms.projectName"
            @update:model-value="dialogs.updateIteration()"
            id="projectName"
            maxlength="60"
            placeholder="同名项目沿用历史记忆与版本，留空独立创建"
          />
        </label>
        <div class="row" style="margin-top: 14px">
          <b>交付方式</b>
          <span class="accent">完整项目代码</span>
        </div>
        <small>
          请在需求中写明目标平台和技术栈，例如微信小程序、Python 或 Web。交付源码、配置和运行说明。
        </small>
        <div>
          <label>
            Token 模式
            <ElSelect
              :show-arrow="false"
              :offset="5"
              id="tokenMode"
              v-model="forms.tokenMode"
              @change="dialogs.updateIteration()"
              aria-label="Token 模式"
            >
              <ElOption label="节省模式" value="1" />
              <ElOption label="完整模式" value="0" />
            </ElSelect>
          </label>
          <small id="tokenHint">
            系统默认{{ forms.defaultLean ? '节省模式' : '完整模式' }}，切换仅对本次{{
              dialogs.iteration ? '迭代' : '项目'
            }}生效。
          </small>
        </div>
        <label>
          项目需求
          <ElInput
            type="textarea"
            v-model="forms.task"
            :rows="4"
            id="task"
            ref="taskInput"
            maxlength="1000"
            placeholder="例如，开发一款带剧情和多人对战的 3D 塔防游戏"
          />
        </label>
        <div class="row">
          <ElButton id="analyze" @click="analyze">匹配岗位</ElButton>
          <ElCheckbox id="ai" v-model="forms.ai">使用 AI 深度分析</ElCheckbox>
        </div>
        <small>
          优先复用已有岗位。深度分析会额外调用一次项目经理。仅在团队缺少必要能力时自动新增综合岗位并参与本轮。
        </small>
        <div id="result">{{ forms.matching ? '正在分析…' : '' }}</div>
        <div class="row">
          <b id="peopleCount">参与岗位 · 已选 {{ forms.selected.length }} / {{ forms.staff.length }}</b>
          <ElButton id="all" @click="dialogs.selectAll(true)" class="push link">全选</ElButton>
          <ElButton class="link" id="none" @click="dialogs.selectAll(false)">清空</ElButton>
        </div>
        <ElCheckboxGroup id="people" v-model="forms.selected" @change="dialogs.markRoles()">
          <ElCheckbox v-for="r in forms.staff" :key="r.id" :value="r.id" :title="r.duty">
            {{ r.name }}
          </ElCheckbox>
        </ElCheckboxGroup>

        <small id="hint">
          程序员负责工程实现，源码检查通过后打包。预计至少调用 {{ forms.selected.length }} 次
          Codex。复核、补岗和派单会额外消耗额度。
        </small>
      </div>
      <div class="dialogFooter">
        <div class="row">
          <ElButton class="push" id="cancel" @click="dialogs.close()">关闭</ElButton>
          <ElButton type="primary" class="primary" :loading="forms.sending" id="send" @click="dialogs.send()">
            开始协作
          </ElButton>
        </div>
      </div>
    </ElForm>
  </Modal>
  <Modal name="confirmation" :title="dialogs.confirmation?.title || '确认删除'">
    <div class="dialogBody">
      <span class="warningIcon">
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        >
          <path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7" />
        </svg>
      </span>
      <p id="confirmText">{{ dialogs.confirmation?.text }}</p>
    </div>
    <div class="dialogFooter row">
      <ElButton class="push" autofocus @click="dialogs.close()">取消</ElButton>
      <ElButton id="confirmYes" @click="dialogs.confirm()">确认删除</ElButton>
    </div>
  </Modal>
</template>
