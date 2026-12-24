import type { Run, WorkEvent } from '../types'
import { person, stageIds } from './runs'
export function message(state: Run, e: WorkEvent) {
  const nameOf = (id: number) => person(state, id)?.name || '系统'

  const { lead, implementer, reviewer } = stageIds(state)
  const d = typeof e.data === 'object' && !Array.isArray(e.data) ? e.data : {},
    i = e.role
  const next = state.project.roles[state.project.roles.findIndex((r) => r.id === i) + 1]?.name || '调度器'
  const first = state.project.roles[0]?.name || '调度器'
  if (e.kind === 'release')
    return ['交付服务', '全体成员', '本地 Git 提交 ' + d.commit.slice(0, 10) + ' · ' + d.files.join('、')]
  if (e.kind === 'testing') return ['自动测试', '', '正在检查项目源码']
  if (e.kind === 'check')
    return [
      '自动测试',
      '程序员',
      d.errors.length ? d.errors.join('；') : d.passed?.join('、') || '浏览器冒烟测试通过',
    ]
  if (e.kind === 'reviewed')
    return [
      nameOf(lead),
      '岗位管理',
      d.proposals.length ? '已复核能力缺口，按职责合并岗位。' : '已有岗位可以承担，无需新增。',
    ]
  if (e.kind === 'review')
    return [nameOf(i), nameOf(lead), '请复核岗位需求，优先内部调配：' + e.data.join('、')]
  if (e.kind === 'staff')
    return [
      nameOf(i),
      '岗位管理',
      Array.isArray(e.data) ? '已入库 ' + e.data.join('、') : '已加入当前项目：' + d.joined.join('、'),
    ]
  if (e.kind === 'dispatch') return [nameOf(lead), '', '正在为 ' + e.data.join('、') + ' 分配任务']
  if (e.kind === 'assignment')
    return [
      nameOf(lead),
      nameOf(d.id),
      '任务：' + d.task + '\n交付物：' + d.deliverable + '\n验收标准：' + d.acceptance,
    ]
  if (e.kind === 'task') return ['任务发起人', first, e.data]
  if (e.kind === 'start')
    return [
      nameOf(i),
      '',
      '开始执行：' + (state.project.assignments?.find((a) => a.id === i)?.task || person(state, i)?.duty),
    ]
  if (e.kind === 'done') return ['系统', '全体成员', e.data || '验收通过，已更新游戏赛道。']
  if (e.kind === 'error') return [nameOf(i), '任务中止', e.data]
  if (e.kind === 'retry')
    return [
      reviewer ? nameOf(reviewer) : '自动测试',
      nameOf(implementer || e.role),
      '第 ' + e.cycle + ' 轮未通过，请返修。' + [d.errors, d.issues].flat().filter(Boolean).join('；'),
    ]
  if (e.kind === 'report')
    return [
      '模拟引擎',
      nameOf(reviewer),
      d.errors?.length
        ? '检查未通过：' + d.errors.join('；')
        : d.simulation
          ? '无伤通关，用时 ' +
            d.simulation.seconds +
            ' 秒，共 ' +
            d.simulation.waves +
            ' 波车流，得分 ' +
            d.simulation.score +
            '。'
          : '关卡参数检查通过。',
    ]
  if (state.project.mode !== 'race' || (![lead, implementer, reviewer].includes(i) && i !== 2))
    return [
      nameOf(i),
      ['web', 'mini', 'code'].includes(state.project.mode) ? (i === 3 ? '自动测试' : '项目组') : '项目组',
      [d.summary, d.handoff].filter(Boolean).join('\n') || '已提交专业方案',
    ]
  if (i === lead) return [nameOf(i), next, [d.tasks].flat().join(' ')]
  if (i === 2)
    return [
      nameOf(i),
      next,
      `《${d.title ?? '未提供'}》 · ${d.goal ?? '未提供'} 米 · ${d.lives ?? '未提供'} 条命\n${d.difficulty || ''}`,
    ]
  if (i === implementer)
    return [
      nameOf(i),
      nameOf(reviewer),
      `提交第 ${e.cycle} 版《${d.title ?? '未提供'}》，${d.waves?.length || 0} 波循环。巡航 ${d.cruise ?? '未提供'}，间隔 ${d.gap ?? '未提供'}，计分 ${d.points ?? '未提供'}。`,
    ]
  return [
    nameOf(reviewer),
    '调度器',
    d.pass === true ? '审核通过。' : '审核未通过。' + [d.issues].flat().join('；'),
  ]
}
const flowLabels = {
  task: '提出需求',
  assignment: '派单',
  output: '提交成果',
  review: '申请复核',
  reviewed: '复核意见',
  start: '开始执行',
  testing: '自动测试',
  check: '检查结果',
  release: '项目交付',
  done: '任务完成',
  error: '任务中止',
  retry: '返修',
  report: '模拟验证',
  staff: '团队调整',
  dispatch: '分配任务',
}
export function describeEvent(state: Run, e: WorkEvent, k: number) {
  const m = message(state, e)
  const [from, to, text] = m,
    d = typeof e.data === 'object' && !Array.isArray(e.data) ? e.data : {}
  const event = [
    'start',
    'testing',
    'check',
    'release',
    'done',
    'error',
    'report',
    'staff',
    'dispatch',
    'retry',
  ].includes(e.kind)
  const issue = ['retry', 'error'].includes(e.kind) || d?.errors?.length || d?.pass === false
  const label = flowLabels[e.kind] || '工作记录'
  const symbol = issue ? 'M12 7v6m0 4v.1' : e.kind === 'done' ? 'm7 12 3 3 7-7' : ''
  const title =
    e.kind === 'start'
      ? from + ' 开始执行'
      : e.kind === 'error'
        ? from + ' · 任务中止'
        : e.kind === 'check' && issue
          ? '检查未通过'
          : e.kind === 'retry'
            ? from + ' · 返修'
            : label
  const info =
    e.kind === 'start'
      ? state.project.assignments?.find((a) => a.id === e.role)?.task || person(state, e.role)?.duty || ''
      : e.kind === 'release'
        ? `Git ${d.commit.slice(0, 10)} · ${d.files.length} 个交付文件`
        : text

  return { e, k, d, from, to, text, event, issue, label, symbol, title, info }
}
