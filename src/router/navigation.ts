export const paths: Record<string, string> = {
  roles:
    'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 3a4 4 0 1 1 0 8 4 4 0 1 1 0-8M17 4q6 3 0 7M18 15q4 1 4 6',
  history: 'M21 12a9 9 0 1 1-5-8M8 11l4 4L22 5',
  live: 'M2 12h5l3-8 4 16 3-8h5',
  time: 'M12 3a9 9 0 1 0 .01 0M12 7v5l4 2',
  full: 'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
}
Object.assign(paths, {
  home: 'M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z',
  projects: 'M2 6h8l2 3h10v11H2zM2 6V4h7l2 2',
  board: 'M3 4h18v16H3zM8 8v8m4-8v4m4-4v6',
  messages: 'M3 4h18v13H9l-6 4zM7 9h10M7 13h6',
  docs: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  cost: 'M3 6h17v14H3zM3 6l14-3v3m4 4h-7v6h7z',
  settings: 'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7zM13 10h4v4h-4zM7 16h4v4H7z',
})
export const pages: Record<string, string> = {
  home: '工作台',
  roles: 'AI 岗位管理',
  projects: '项目管理',
  board: '任务看板',
  live: '进行中',
  history: '已完成',
  messages: '内部消息',
  docs: '知识库',
  cost: '成本中心',
  settings: '系统设置',
}
export const labels: Record<string, string> = { home: '工作空间', board: '任务协作', messages: '资源与管理' }
