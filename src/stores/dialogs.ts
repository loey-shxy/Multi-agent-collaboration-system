import { defineStore } from 'pinia'
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus/es/components/message/index'
import { useCompany } from './company'
import { build } from '../api'
import { delivered } from '../composables/runs'
import type { Role } from '../types'

export const useDialogs = defineStore('dialogs', () => {
  const view = useCompany()
  const router = useRouter()
  const active = ref('')
  const forms = reactive({
    query: '',
    brief: '',
    roleName: '',
    model: '',
    duty: '',
    promptText: '',
    editing: 0,
    noteProject: '',
    noteText: '',
    receiver: 0,
    kind: '',
    projectName: '',
    task: '',
    tokenMode: '1',
    ai: false,
    matching: false,
    sending: false,
    selected: [] as number[],
    staff: [] as Role[],
    defaultLean: true,
  })
  const iteration = ref<{ name: string; roles: number[]; commit: string; customRoles?: boolean }>()
  const baseCommit = computed(() =>
    forms.tokenMode === '0' && iteration.value?.name === forms.projectName.trim()
      ? iteration.value?.commit || ''
      : '',
  )
  function close() {
    if (!forms.matching) active.value = ''
  }
  function findTask() {
    if (active.value) return
    forms.query = ''
    active.value = 'quickSearch'
  }
  function choose(ids: number[]) {
    forms.staff = view.staff
    forms.selected = forms.staff.filter((r) => ids.includes(r.id)).map((r) => r.id)
  }
  function markRoles() {
    if (iteration.value) iteration.value.customRoles = true
  }
  function selectAll(all: boolean) {
    markRoles()
    choose(all ? view.staff.map((r) => r.id) : [])
  }
  function updateIteration() {
    if (iteration.value && !iteration.value.customRoles)
      choose(baseCommit.value ? [3] : iteration.value.roles)
  }
  function openProject(task = '') {
    if (view.disabled) return
    iteration.value = undefined
    forms.defaultLean = !!view.company.settings.economy
    forms.tokenMode = forms.defaultLean ? '1' : '0'
    forms.projectName = ''
    forms.task = task
    choose(
      view.staff
        .filter((p) => [1, 3, 4].includes(p.id) || p.name.replace(/\s/g, '').toLowerCase() === 'ui设计师')
        .map((p) => p.id),
    )
    active.value = 'form'
  }
  function iterate(id: string, full = false) {
    const item = view.runs.find((a) => a.id === id)
    if (!item || view.disabled) return
    openProject()
    const name = item.project.project || item.title
    const last = view.runs.find((a) => (a.project.project || a.title) === name && delivered(a))
    iteration.value = {
      name,
      roles: [...new Set([...item.project.roles.map((r) => r.id), 3])],
      commit: last?.project.mode === 'web' ? delivered(last).commit : '',
    }
    forms.projectName = name
    if (full) {
      forms.tokenMode = '0'
      forms.task = '保留已有功能与界面，修复可复现的问题并优化交互细节。'
    }
    updateIteration()
  }
  async function analyze() {
    const task = forms.task.trim()
    if (!task) {
      ElMessage.error('请先描述项目需求')
      return
    }
    forms.matching = true
    try {
      const result = await view.change({
        action: 'staff',
        task,
        economy: forms.tokenMode === '1',
        ai: forms.ai,
      })
      markRoles()
      choose([...result.selected, 3])
      ElMessage.success(
        result.added.length
          ? '匹配完成，新增 ' + result.added.length + ' 个岗位 · ' + result.added.join('、')
          : '已匹配现有岗位，无需新增',
      )
    } finally {
      forms.matching = false
    }
  }
  async function send() {
    if (forms.sending || forms.matching) return
    forms.sending = true
    try {
      const result = await build({
        baseCommit: baseCommit.value,
        economy: forms.tokenMode === '1',
        project: forms.projectName,
        task: forms.task,
        mode: 'project',
        selected: forms.selected,
      })
      view.pending = result.id
      forms.brief = ''
      close()
      await router.push('/live')
      ElMessage.success('任务已提交，正在启动团队')
      await view.poll()
    } finally {
      forms.sending = false
    }
  }
  function edit(id?: number) {
    const r = view.staff.find((r) => r.id === id)
    Object.assign(forms, {
      editing: r?.id || 0,
      roleName: r?.name || '',
      model: r?.model || '',
      duty: r?.duty || '',
      promptText: r?.prompt || '',
    })
    active.value = 'editor'
  }
  async function saveRole() {
    const id = forms.editing
    await view.change({
      action: id ? 'edit' : 'add',
      id: id || undefined,
      name: forms.roleName,
      model: forms.model,
      duty: forms.duty,
      prompt: forms.promptText,
    })
    close()
    ElMessage.success(id ? '岗位已更新' : '岗位已新增')
  }
  function newNote(kind: string) {
    Object.assign(forms, {
      kind,
      noteProject: view.current?.live ? view.current.project.project || '' : '',
      receiver: 0,
      staff: view.staff,
      noteText: '',
    })
    active.value = 'noteDialog'
  }
  async function saveNote() {
    await view.save(
      { kind: forms.kind, body: forms.noteText, project: forms.noteProject, target: forms.receiver },
      forms.kind === 'doc' ? '知识已保存' : '团队消息已发送',
    )
    close()
  }
  const confirmation = ref<{ title: string; text: string; action: () => Promise<void> }>()
  function removeRole(id: number) {
    const role = view.staff.find((r) => r.id === id)
    if (!role) return
    confirmation.value = {
      title: '删除岗位',
      text: '确定删除「' + role.name + '」吗？历史记录和进行中的任务将保留。',
      action: async () => {
        await view.change({ action: 'delete', id })
        ElMessage.success('岗位已删除')
      },
    }
    active.value = 'confirmation'
  }
  function removeDoc(id: number) {
    confirmation.value = {
      title: '删除知识',
      text: '确定删除这条共享知识吗？删除后无法恢复。',
      action: () => view.save({ kind: 'remove', id }, '知识已删除'),
    }
    active.value = 'confirmation'
  }
  async function confirm() {
    close()
    await confirmation.value.action()
  }
  return {
    forms,
    active,
    iteration,
    baseCommit,
    close,
    findTask,
    openProject,
    iterate,
    updateIteration,
    markRoles,
    selectAll,
    analyze,
    send,
    edit,
    saveRole,
    newNote,
    saveNote,
    removeRole,
    removeDoc,
    confirmation,
    confirm,
  }
})
