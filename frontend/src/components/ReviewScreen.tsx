import { useMemo, useState } from 'react'
import { Rocket, Sparkles } from 'lucide-react'
import { applyEdit, pushToJira } from '../lib/api'
import type { PushResult, Requirement, RequirementSet } from '../lib/types'
import { RequirementsTable } from './RequirementsTable'
import { ChatPanel } from './ChatPanel'
import { PushDialog } from './PushDialog'

interface Props {
  sessionId: string
  initialSet: RequirementSet
  onPushed: (
    result: PushResult,
    finalSet: RequirementSet,
    projectKey: string,
    fixVersion: string,
  ) => void
}

interface LogEntry {
  kind: 'user' | 'agent' | 'system' | 'warning'
  text: string
}

export function ReviewScreen({ sessionId, initialSet, onPushed }: Props) {
  const [set, setSet] = useState<RequirementSet>(initialSet)
  const [log, setLog] = useState<LogEntry[]>([
    {
      kind: 'system',
      text: `Extracted ${initialSet.requirements.length} requirements from "${initialSet.prd_title}".`,
    },
    ...(initialSet.notes
      ? [{ kind: 'agent' as const, text: initialSet.notes }]
      : []),
  ])
  const [editing, setEditing] = useState(false)
  const [showPush, setShowPush] = useState(false)

  const stats = useMemo(() => {
    const epics = set.requirements.filter((r) => r.type === 'Epic').length
    const stories = set.requirements.filter((r) => r.type === 'Story').length
    const tasks = set.requirements.filter((r) => r.type === 'Task').length
    return { epics, stories, tasks }
  }, [set])

  async function handleInstruction(instruction: string) {
    setEditing(true)
    setLog((l) => [...l, { kind: 'user', text: instruction }])
    try {
      const res = await applyEdit(sessionId, instruction)
      setSet(res.requirement_set)
      setLog((l) => [...l, { kind: 'agent', text: res.summary }])
      res.warnings.forEach((w) =>
        setLog((l) => [...l, { kind: 'warning', text: w }]),
      )
    } catch (e) {
      setLog((l) => [
        ...l,
        { kind: 'warning', text: e instanceof Error ? e.message : 'Edit failed' },
      ])
    } finally {
      setEditing(false)
    }
  }

  function handleFieldEdit(updated: Requirement) {
    setSet((prev) => ({
      ...prev,
      requirements: prev.requirements.map((r) =>
        r.id === updated.id ? updated : r,
      ),
    }))
  }

  async function handlePush(projectKey: string, fixVersion: string) {
    const res = await pushToJira(sessionId, projectKey, fixVersion)
    onPushed(res.result, res.requirement_set, projectKey, fixVersion)
  }

  return (
    <div className="max-w-[1600px] mx-auto px-8 py-12">
      {/* Header bar */}
      <div className="flex items-end justify-between mb-8">
        <div>
          <p className="eyebrow mb-3">Step 02 — Review &amp; refine</p>
          <h2 className="font-display text-4xl font-light leading-tight">
            {set.prd_title || 'Untitled PRD'}
          </h2>
          <div className="mt-4 flex items-center gap-6 font-mono text-[11px] uppercase tracking-widest text-ink-mute">
            <Stat label="Epics" value={stats.epics} />
            <Sep />
            <Stat label="Stories" value={stats.stories} />
            <Sep />
            <Stat label="Tasks" value={stats.tasks} />
            <Sep />
            <span className="text-ink-faint">
              Source: {set.prd_source ?? 'unknown'}
            </span>
          </div>
        </div>
        <button onClick={() => setShowPush(true)} className="btn-primary">
          <Rocket className="w-3 h-3" />
          Accept &amp; push to Jira
        </button>
      </div>

      <div className="rule-thick mb-6" />

      {/* Layout: table on left (wide), chat on right (narrow) */}
      <div className="grid grid-cols-12 gap-6">
        <div className="col-span-12 xl:col-span-9">
          <RequirementsTable
            set={set}
            sessionId={sessionId}
            onFieldEdit={handleFieldEdit}
          />
        </div>

        <aside className="col-span-12 xl:col-span-3">
          <div className="sticky top-6 editorial-card">
            <div className="px-5 py-4 border-b border-ink/10 flex items-center gap-2">
              <Sparkles className="w-3.5 h-3.5 text-amber-flame" />
              <h3 className="eyebrow">Refine with the agent</h3>
            </div>
            <ChatPanel
              log={log}
              busy={editing}
              onSubmit={handleInstruction}
            />
          </div>
        </aside>
      </div>

      {showPush && (
        <PushDialog
          onCancel={() => setShowPush(false)}
          onConfirm={handlePush}
        />
      )}
    </div>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <span>
      <span className="font-display text-base text-ink mr-1.5 normal-case font-normal">
        {value}
      </span>
      {label}
    </span>
  )
}

function Sep() {
  return <span className="text-ink-faint">·</span>
}
