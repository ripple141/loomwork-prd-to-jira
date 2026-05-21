import { useMemo } from 'react'
import {
  CheckCircle2,
  Circle,
  CircleDot,
  ExternalLink,
  GitBranch,
  Layers,
  ListChecks,
} from 'lucide-react'
import type { PushResult, Requirement, RequirementSet } from '../lib/types'

interface Props {
  set: RequirementSet
  result: PushResult
  projectKey: string
  fixVersion: string
}

// Mock board columns. Newly-created Jira issues all start in "To Do"; the other
// columns are shown empty so the board structure is recognizable from second one.
const COLUMNS = [
  { key: 'todo', label: 'To Do', icon: Circle },
  { key: 'in_progress', label: 'In Progress', icon: CircleDot },
  { key: 'in_review', label: 'In Review', icon: CircleDot },
  { key: 'done', label: 'Done', icon: CheckCircle2 },
] as const

export function KanbanScreen({ set, result, projectKey, fixVersion }: Props) {
  const epics = useMemo(
    () => set.requirements.filter((r) => r.type === 'Epic'),
    [set.requirements],
  )

  // Map: epic_id -> list of (story + tasks) under it. Tasks roll up to their story's epic.
  const swimlanes = useMemo(() => {
    const map = new Map<string, Requirement[]>()
    epics.forEach((e) => map.set(e.id, []))

    for (const r of set.requirements) {
      if (r.type === 'Story' && r.parent_id) {
        map.get(r.parent_id)?.push(r)
      } else if (r.type === 'Task' && r.parent_id) {
        const story = set.requirements.find((s) => s.id === r.parent_id)
        if (story?.parent_id) {
          map.get(story.parent_id)?.push(r)
        }
      }
    }
    return map
  }, [epics, set.requirements])

  const created = result.created.length
  const errors = result.errors.length
  const skipped = result.skipped.length

  return (
    <div className="max-w-[1800px] mx-auto px-8 py-12">
      {/* Header */}
      <div className="grid grid-cols-12 gap-8 mb-10">
        <div className="col-span-12 lg:col-span-8">
          <p className="eyebrow mb-3">Step 03 — Track</p>
          <h2 className="font-display text-5xl font-light leading-tight tracking-tight">
            Shipped to{' '}
            <span className="font-mono text-3xl text-amber-flame align-middle">
              {projectKey}
            </span>{' '}
            <span className="text-ink-mute">·</span>{' '}
            <em className="italic font-normal">{fixVersion}</em>
          </h2>
          <p className="mt-4 font-body text-ink-soft text-base max-w-2xl leading-relaxed">
            Below is a board view of the work just created. In Jira, every item
            is tagged with{' '}
            <code className="font-mono text-sm bg-paper-soft px-1.5 py-0.5">
              fixVersion = "{fixVersion}"
            </code>
            , the parent links are set, and dependencies are wired with{' '}
            <em>blocks</em> relationships.
          </p>
        </div>
        <div className="col-span-12 lg:col-span-4 flex flex-col items-end justify-end">
          <div className="flex items-baseline gap-8 font-mono text-[10px] uppercase tracking-widest text-ink-mute">
            <Stat label="Created" value={created} accent="text-signal-go" />
            {errors > 0 && (
              <Stat label="Errors" value={errors} accent="text-signal-stop" />
            )}
            {skipped > 0 && (
              <Stat label="Skipped" value={skipped} accent="text-signal-warn" />
            )}
          </div>
          {result.board_url && (
            <a
              href={result.board_url}
              target="_blank"
              rel="noreferrer"
              className="btn-primary mt-4"
            >
              Open in Jira <ExternalLink className="w-3 h-3" />
            </a>
          )}
        </div>
      </div>

      <div className="rule-thick mb-6" />

      {/* Error/skip notices */}
      {(errors > 0 || skipped > 0) && (
        <div className="mb-6 grid gap-3">
          {result.errors.map((e, i) => (
            <div
              key={`err-${i}`}
              className="border-l-4 border-signal-stop bg-signal-stop/5 px-4 py-3 font-mono text-xs"
            >
              <span className="eyebrow text-signal-stop mr-2">Error</span>
              <span className="text-ink-soft">
                {e.local_id}: {e.error}
              </span>
            </div>
          ))}
          {result.skipped.map((s, i) => (
            <div
              key={`skip-${i}`}
              className="border-l-4 border-signal-warn bg-signal-warn/5 px-4 py-3 font-mono text-xs"
            >
              <span className="eyebrow text-signal-warn mr-2">Skipped</span>
              <span className="text-ink-soft">
                {s.local_id}: {s.reason}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Board */}
      <div className="space-y-10">
        {epics.length === 0 && (
          <div className="text-center py-20 text-ink-mute font-body">
            No epics in this push.
          </div>
        )}

        {epics.map((epic) => (
          <EpicSwimlane
            key={epic.id}
            epic={epic}
            items={swimlanes.get(epic.id) ?? []}
          />
        ))}
      </div>
    </div>
  )
}

function Stat({
  label,
  value,
  accent,
}: {
  label: string
  value: number
  accent: string
}) {
  return (
    <div className="text-right">
      <p className={`font-display text-4xl font-light leading-none ${accent}`}>
        {value}
      </p>
      <p className="mt-1">{label}</p>
    </div>
  )
}

function EpicSwimlane({
  epic,
  items,
}: {
  epic: Requirement
  items: Requirement[]
}) {
  // All Created items live in "todo" for a fresh board. Distribute deterministically
  // across columns ONLY if you want a richer demo — for honesty, we put them all in todo.
  const byColumn: Record<string, Requirement[]> = {
    todo: items,
    in_progress: [],
    in_review: [],
    done: [],
  }

  return (
    <section className="editorial-card">
      {/* Swimlane header */}
      <div className="px-6 py-4 border-b border-ink/10 flex items-center justify-between bg-paper-soft">
        <div className="flex items-center gap-3">
          <Layers className="w-4 h-4 text-amber-flame" />
          <div>
            <p className="eyebrow mb-0.5">Epic</p>
            <h3 className="font-display text-lg font-semibold leading-none">
              {epic.title}
            </h3>
          </div>
        </div>
        <div className="flex items-center gap-4 font-mono text-[10px] uppercase tracking-widest text-ink-mute">
          {epic.jira_key && (
            <span className="text-amber-flame">{epic.jira_key}</span>
          )}
          <span>
            {items.length} item{items.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      {/* Columns */}
      <div className="grid grid-cols-4 gap-px bg-ink/10">
        {COLUMNS.map((col) => {
          const Icon = col.icon
          const colItems = byColumn[col.key]
          return (
            <div key={col.key} className="bg-paper-soft min-h-[160px] p-3">
              <div className="flex items-center gap-2 mb-3 px-1">
                <Icon className="w-3 h-3 text-ink-mute" />
                <span className="eyebrow">{col.label}</span>
                <span className="font-mono text-[10px] text-ink-faint ml-auto">
                  {colItems.length}
                </span>
              </div>
              <div className="space-y-2">
                {colItems.map((item) => (
                  <Card key={item.id} item={item} />
                ))}
                {colItems.length === 0 && (
                  <div className="border border-dashed border-ink/15 h-16" />
                )}
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}

function Card({ item }: { item: Requirement }) {
  const Icon = item.type === 'Story' ? GitBranch : ListChecks
  const accent =
    item.type === 'Story' ? 'border-l-ink' : 'border-l-ink-faint'

  return (
    <div
      className={`bg-paper border border-ink/10 border-l-2 ${accent} px-3 py-2.5 hover:shadow-md transition-shadow`}
    >
      <div className="flex items-start gap-2">
        <Icon className="w-3 h-3 mt-1 text-ink-mute flex-shrink-0" />
        <div className="flex-1 min-w-0">
          <p className="font-body text-xs leading-snug text-ink font-medium">
            {item.title}
          </p>
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            {item.jira_key && (
              <span className="font-mono text-[9px] text-amber-flame">
                {item.jira_key}
              </span>
            )}
            <span className={`pill ${pillFor(item.priority)} !text-[8px] !px-1.5`}>
              {item.priority}
            </span>
            <span className="font-mono text-[9px] text-ink-faint">
              {item.size}
            </span>
            {item.assignee && (
              <span className="font-mono text-[9px] text-ink-mute truncate">
                · {item.assignee}
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function pillFor(p: Requirement['priority']): string {
  return {
    Highest: 'pill-highest',
    High: 'pill-high',
    Medium: 'pill-medium',
    Low: 'pill-low',
    Lowest: 'pill-lowest',
  }[p]
}
