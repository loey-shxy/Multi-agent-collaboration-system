import type { Snapshot, Usage } from '../types'
export function person(s: Snapshot, i: number) {
  return s.project.roles.find((r) => r.id === i)
}
export function color(i: number) {
  return i ? colors[1 + ((i - 1) % (colors.length - 1))] : colors[0]
}
export const colors = ['#73859e', '#537bf2', '#9962dd', '#13a39d', '#e99831', '#8953d5']
export const clock = (t: number) => new Date(t * 1000).toLocaleTimeString('zh-CN', { hour12: false })
export const date = (s: string) =>
  s.slice(0, 4) +
  '-' +
  s.slice(4, 6) +
  '-' +
  s.slice(6, 8) +
  '  ' +
  s.slice(9, 11) +
  ':' +
  s.slice(11, 13) +
  ':' +
  s.slice(13, 15)

export function stageIds(s: Snapshot) {
  return s.project.stages || { lead: 1, implementer: 3, reviewer: 4 }
}
export const modes: Record<string, string> = {
  mini: '完整项目代码 · 微信小程序',
  code: '完整项目代码',
  web: 'Web 应用',
  plan: '历史方案 · 无源码',
  race: '历史赛车关卡',
}
export const fmt = (n: number) => (n == null ? '—' : n.toLocaleString('zh-CN'))
export const stamp = (t: number) => new Date(t * 1000).toLocaleString('zh-CN', { hour12: false })
export const delivered = (s: Snapshot) => s.events.findLast((e) => e.kind === 'release')?.data
export const elapsed = (n: number) =>
  [Math.floor(n / 3600), Math.floor(n / 60) % 60, Math.floor(n) % 60]
    .map((x) => String(Math.max(0, x)).padStart(2, '0'))
    .join(':')
export function describe(s: Snapshot) {
  const { lead, implementer, reviewer } = stageIds(s)
  const ev = s.events,
    last = ev.at(-1),
    cycle = last?.cycle || 1
  const output = (i: number) => {
    const event =
      ev.findLast((e) => e.kind === 'output' && e.role === i) ||
      ev.findLast((e) => e.kind === 'assignment' && e.role === i)
    return event?.kind === 'output' || event?.kind === 'assignment' ? event : undefined
  }
  const passed =
    last?.kind === 'done' ||
    (s.legacy &&
      output(4)?.data.pass === true &&
      !ev.findLast((e) => e.kind === 'report')?.data.errors?.length)
  const live = !!ev.length && !s.legacy && !passed && last?.kind !== 'error'
  const title =
    s.project.project && s.project.project !== s.id
      ? s.project.project
      : s.project.mode !== 'race'
        ? String(ev[0]?.data || '项目方案').slice(0, 32)
        : output(implementer)?.data.title ||
          output(2)?.data.title ||
          output(lead)?.data.prd?.title ||
          '赛车关卡开发'
  const request = ev.find((e) => e.kind === 'task')
  const task = request
  const total = task ? (live ? task.at : elapsed(last.at - task.at)) : '未记录'
  const roles = s.project.roles.map(({ id: i }) => {
    const start = ev.findLast((e) => e.role === i && ['start', 'dispatch'].includes(e.kind)),
      end = output(i)
    const active =
      live &&
      ['start', 'dispatch'].includes(
        ev.findLast((e) => e.role === i && ['start', 'dispatch', 'output', 'assignment'].includes(e.kind))
          ?.kind,
      )
    const waiting =
      (s.project.mode === 'race' &&
        [implementer, reviewer].includes(i) &&
        (last?.kind === 'retry' || (end?.cycle || 0) < cycle)) ||
      (['web', 'mini', 'code'].includes(s.project.mode) && i === 3 && !passed)
    const ok =
      !!end &&
      (i !== lead || s.project.managerOnly || ev.some((e) => e.role === lead && e.kind === 'output')) &&
      !waiting &&
      !active &&
      (s.project.mode === 'plan' || i !== reviewer || passed)
    const status = active
      ? start.kind === 'dispatch'
        ? '派单中'
        : cycle > 1 && (i === implementer || (['web', 'mini', 'code'].includes(s.project.mode) && i === 3))
          ? '返修中'
          : '工作中'
      : last?.kind === 'testing' && i === 3
        ? '测试中'
        : ok
          ? '已完成'
          : live
            ? '等待中'
            : '已停止'
    let began = null,
      spent = 0
    for (const e of ev) {
      if (e.role !== i) continue
      if (['dispatch', 'start'].includes(e.kind)) began = e.at
      if (began !== null && ['assignment', 'output'].includes(e.kind)) {
        spent += Math.max(0, e.at - began)
        began = null
      }
    }
    return {
      i,
      active,
      ok,
      status,
      start,
      end,
      spent,
      tm: active ? start.at : start && end && !waiting ? elapsed(spent) : '—',
    }
  })
  return {
    ...s,
    last,
    cycle,
    passed,
    live,
    title,
    task,
    total,
    roles,
    done: roles.filter((x) => x.ok).length,
  }
}
export const route = (s: { id: string; live: boolean }) => (s.live ? '#live' : '#history/' + s.id)
export function usageTotals(rows: Usage[]) {
  const total = { calls: 0, measured: 0, inputs: 0, outputs: 0 }
  for (const r of rows) {
    total.calls += r.calls
    total.measured += r.measured ?? (r.inputs == null ? 0 : r.calls)
    total.inputs += r.inputs || 0
    total.outputs += r.outputs || 0
  }
  return total
}
