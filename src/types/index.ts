export interface Role {
  id: number
  name: string
  model?: string
  duty: string
  prompt?: string
}
interface EventDetails {
  id?: number
  title?: string
  goal?: number
  lives?: number
  difficulty?: string
  waves?: unknown[]
  cruise?: number
  gap?: number
  points?: number
  prd?: { title?: string }
  tasks?: string[]
  summary?: string
  handoff?: string
  task?: string
  deliverable?: string
  acceptance?: string
  proposals?: unknown[]
  joined?: string[]
  simulation?: { seconds: number; waves: number; score: number }
  pass?: boolean
  errors?: string[]
  issues?: string[]
  passed?: string[]
  commit?: string
  files?: string[]
}
type EventOf<K extends string, T> = { [P in K]: { kind: P; data: T } }[K]
export type WorkEvent = { role: number; at: number; cycle?: number } & (
  | EventOf<'task' | 'done' | 'error' | 'start' | 'testing', string>
  | EventOf<'dispatch' | 'review', string[]>
  | EventOf<'staff', string[] | EventDetails>
  | EventOf<'assignment' | 'release' | 'check' | 'report' | 'retry' | 'output' | 'reviewed', EventDetails>
)

export interface Usage {
  run: string
  role: string
  calls: number
  measured?: number
  inputs: number
  outputs: number
}
export interface Day {
  day: string
  missing: number
  roles: Pick<Usage, 'role' | 'inputs' | 'outputs'>[]
}
export interface Company {
  today: { calls: number }
  settings: Record<string, number>
  usage: Usage[]
  tokenHistory: Day[]
  totals: { calls: number; inputs: number; outputs: number; cost: number; priced: number }
  calls: Array<{
    at: number
    role: string
    run: string
    model: string
    tokensIn: number
    tokensOut: number
    cost: number
    status: string
  }>
  notes: Array<{ id: number; project: string; kind: string; body: string; target: number; at: number }>
}
export interface Snapshot {
  preview?: boolean
  runs: string[]
  staff: Role[]
  company: Company
  busy: boolean
  id: string
  legacy: boolean
  events: WorkEvent[]
  project: {
    project: string
    mode: string
    roles: Role[]
    managerOnly?: boolean
    economy?: boolean
    baseCommit?: string
    stages?: { lead: number; implementer: number; reviewer: number }
    assignments?: { id: number; task: string }[]
  }
}
export type Run = ReturnType<typeof import('../composables/runs').describe>
