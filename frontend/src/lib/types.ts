// Types that mirror the Python backend models. Kept in sync by hand for now.

export type ItemType = 'Epic' | 'Story' | 'Task'
export type Priority = 'Lowest' | 'Low' | 'Medium' | 'High' | 'Highest'
export type Size = 'XS' | 'S' | 'M' | 'L' | 'XL' | '?'

export interface Requirement {
  id: string
  type: ItemType
  title: string
  description: string
  definition_of_done?: string | null
  parent_id?: string | null
  assignee?: string | null
  assignee_rationale?: string | null
  priority: Priority
  size: Size
  dependency_ids: string[]
  dependency_notes?: string | null
  source_quote?: string | null
  jira_key?: string | null
}

export interface RequirementSet {
  requirements: Requirement[]
  prd_title?: string | null
  prd_source?: string | null
  generated_at: string
  notes?: string | null
}

export interface PushResultCreated {
  local_id: string
  jira_key: string
  type: string
  title: string
}

export interface PushResult {
  created: PushResultCreated[]
  skipped: Array<{ local_id: string; reason: string }>
  errors: Array<{ local_id: string; error: string }>
  board_url?: string | null
}

export interface DiffEntry {
  kind: 'added' | 'removed' | 'modified'
  requirement: Requirement
  changes: Record<string, { old: unknown; new: unknown }>
}

export interface DiffReport {
  added: DiffEntry[]
  removed: DiffEntry[]
  modified: DiffEntry[]
}

export interface SessionState {
  session_id: string
  requirement_set: RequirementSet
  activity_log: string[]
  has_pushed: boolean
}
