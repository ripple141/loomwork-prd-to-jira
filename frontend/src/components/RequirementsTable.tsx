import { useMemo, useState, type ReactNode } from 'react'
import {
  ChevronDown,
  ChevronRight,
  GitBranch,
  Layers,
  ListChecks,
} from 'lucide-react'
import { editField } from '../lib/api'
import type { Requirement, RequirementSet } from '../lib/types'

interface Props {
  set: RequirementSet
  sessionId: string
  onFieldEdit: (updated: Requirement) => void
}

const PRIORITIES = ['Lowest', 'Low', 'Medium', 'High', 'Highest'] as const
const SIZES = ['XS', 'S', 'M', 'L', 'XL', '?'] as const

export function RequirementsTable({ set, sessionId, onFieldEdit }: Props) {
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set())
  const [expandedDetail, setExpandedDetail] = useState<string | null>(null)

  const tree = useMemo(() => buildTree(set.requirements), [set.requirements])

  function toggle(id: string) {
    setCollapsed((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  async function commitField(req: Requirement, field: keyof Requirement, value: unknown) {
    const optimistic = { ...req, [field]: value } as Requirement
    onFieldEdit(optimistic)
    try {
      await editField(sessionId, req.id, field as string, value)
    } catch (e) {
      // Rollback
      onFieldEdit(req)
      console.error('Field edit failed', e)
    }
  }

  return (
    <div className="editorial-card overflow-hidden">
      {/* Column header */}
      <div className="grid grid-cols-[1fr_140px_90px_70px_180px] gap-4 px-6 py-3 border-b-2 border-ink bg-paper">
        <div className="eyebrow">Requirement</div>
        <div className="eyebrow">Assignee</div>
        <div className="eyebrow">Priority</div>
        <div className="eyebrow">Size</div>
        <div className="eyebrow">Dependencies</div>
      </div>

      <div>
        {tree.map((epic) => (
          <EpicBlock
            key={epic.id}
            node={epic}
            collapsed={collapsed}
            toggle={toggle}
            commitField={commitField}
            expandedDetail={expandedDetail}
            setExpandedDetail={setExpandedDetail}
            allReqs={set.requirements}
          />
        ))}
      </div>

      {tree.length === 0 && (
        <div className="px-6 py-16 text-center text-ink-mute font-body">
          No requirements yet.
        </div>
      )}
    </div>
  )
}

interface TreeNode extends Requirement {
  children: TreeNode[]
}

function buildTree(reqs: Requirement[]): TreeNode[] {
  const byId = new Map<string, TreeNode>()
  reqs.forEach((r) => byId.set(r.id, { ...r, children: [] }))
  const roots: TreeNode[] = []
  for (const node of byId.values()) {
    if (node.parent_id && byId.has(node.parent_id)) {
      byId.get(node.parent_id)!.children.push(node)
    } else {
      roots.push(node)
    }
  }
  // Order: epics, then stories, then tasks under each.
  roots.sort(typeOrder)
  for (const node of byId.values()) {
    node.children.sort(typeOrder)
  }
  return roots
}

function typeOrder(a: Requirement, b: Requirement) {
  const order = { Epic: 0, Story: 1, Task: 2 }
  return order[a.type] - order[b.type]
}

interface BlockProps {
  node: TreeNode
  collapsed: Set<string>
  toggle: (id: string) => void
  commitField: (req: Requirement, field: keyof Requirement, value: unknown) => void
  expandedDetail: string | null
  setExpandedDetail: (id: string | null) => void
  allReqs: Requirement[]
}

function EpicBlock(props: BlockProps) {
  const { node, collapsed } = props
  const isCollapsed = collapsed.has(node.id)
  return (
    <div className="border-b border-ink/10 last:border-b-0">
      <Row {...props} indent={0} hasChildren={node.children.length > 0} />
      {!isCollapsed &&
        node.children.map((child) => (
          <StoryBlock key={child.id} {...props} node={child} />
        ))}
    </div>
  )
}

function StoryBlock(props: BlockProps) {
  const { node, collapsed } = props
  const isCollapsed = collapsed.has(node.id)
  return (
    <>
      <Row {...props} indent={1} hasChildren={node.children.length > 0} />
      {!isCollapsed &&
        node.children.map((child) => (
          <Row
            key={child.id}
            {...props}
            node={child}
            indent={2}
            hasChildren={false}
          />
        ))}
    </>
  )
}

interface RowProps extends BlockProps {
  indent: 0 | 1 | 2
  hasChildren: boolean
}

function Row({
  node,
  toggle,
  collapsed,
  commitField,
  expandedDetail,
  setExpandedDetail,
  indent,
  hasChildren,
  allReqs,
}: RowProps) {
  const isCollapsed = collapsed.has(node.id)
  const showDetail = expandedDetail === node.id

  const TypeIcon = node.type === 'Epic' ? Layers : node.type === 'Story' ? GitBranch : ListChecks
  const typeColor =
    node.type === 'Epic'
      ? 'text-amber-flame'
      : node.type === 'Story'
      ? 'text-ink'
      : 'text-ink-mute'

  const indentPx = indent * 28

  const deps = node.dependency_ids
    .map((id) => allReqs.find((r) => r.id === id)?.title)
    .filter(Boolean) as string[]

  return (
    <>
      <div
        className={`grid grid-cols-[1fr_140px_90px_70px_180px] gap-4 px-6 py-3 items-center hover:bg-paper transition-colors group ${
          indent === 0 ? 'bg-paper-soft' : 'bg-transparent'
        }`}
      >
        <div className="flex items-start gap-2" style={{ paddingLeft: indentPx }}>
          {hasChildren ? (
            <button
              onClick={() => toggle(node.id)}
              className="mt-1 text-ink-mute hover:text-ink transition-colors"
              aria-label={isCollapsed ? 'Expand' : 'Collapse'}
            >
              {isCollapsed ? (
                <ChevronRight className="w-3.5 h-3.5" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5" />
              )}
            </button>
          ) : (
            <span className="w-3.5" />
          )}

          <TypeIcon className={`w-3.5 h-3.5 mt-1 flex-shrink-0 ${typeColor}`} />

          <div className="flex-1 min-w-0">
            <InlineText
              value={node.title}
              onCommit={(v) => commitField(node, 'title', v)}
              className={`font-body font-medium text-sm leading-snug ${
                node.type === 'Epic' ? 'font-display text-base font-semibold' : ''
              }`}
            />
            <div className="flex items-center gap-3 mt-1">
              <span className="font-mono text-[9px] uppercase tracking-widest text-ink-faint">
                {node.type}
              </span>
              {node.jira_key && (
                <span className="font-mono text-[9px] uppercase tracking-widest text-amber-flame">
                  {node.jira_key}
                </span>
              )}
              <button
                onClick={() => setExpandedDetail(showDetail ? null : node.id)}
                className="font-mono text-[9px] uppercase tracking-widest text-ink-faint hover:text-amber-flame transition-colors"
              >
                {showDetail ? '— Hide detail' : '+ Detail'}
              </button>
            </div>
          </div>
        </div>

        <InlineText
          value={node.assignee ?? ''}
          placeholder="Unassigned"
          onCommit={(v) => commitField(node, 'assignee', v || null)}
          className="font-mono text-xs text-ink"
        />

        <PriorityPicker
          value={node.priority}
          onChange={(v) => commitField(node, 'priority', v)}
        />

        <SizePicker
          value={node.size}
          onChange={(v) => commitField(node, 'size', v)}
        />

        <div className="font-mono text-[10px] text-ink-mute leading-tight">
          {deps.length > 0 ? (
            deps.map((d, i) => (
              <div key={i} className="truncate">
                ↳ {d}
              </div>
            ))
          ) : node.dependency_notes ? (
            <span className="italic">{node.dependency_notes}</span>
          ) : (
            <span className="text-ink-faint">—</span>
          )}
        </div>
      </div>

      {showDetail && (
        <DetailPanel
          node={node}
          indentPx={indentPx}
          commitField={commitField}
        />
      )}
    </>
  )
}

function DetailPanel({
  node,
  indentPx,
  commitField,
}: {
  node: Requirement
  indentPx: number
  commitField: (req: Requirement, field: keyof Requirement, value: unknown) => void
}) {
  return (
    <div
      className="bg-paper-soft border-t border-ink/10 px-6 py-5 space-y-4"
      style={{ paddingLeft: 24 + indentPx + 28 }}
    >
      <Field label="Description">
        <InlineTextarea
          value={node.description}
          onCommit={(v) => commitField(node, 'description', v)}
        />
      </Field>
      {node.type !== 'Epic' && (
        <Field label="Definition of done">
          <InlineTextarea
            value={node.definition_of_done ?? ''}
            placeholder={node.type === 'Story' ? 'Required for stories' : 'Optional'}
            onCommit={(v) =>
              commitField(node, 'definition_of_done', v || null)
            }
          />
        </Field>
      )}
      {node.assignee_rationale && (
        <Field label="Assignee rationale (from agent)">
          <p className="font-body text-sm text-ink-mute italic">
            {node.assignee_rationale}
          </p>
        </Field>
      )}
      {node.source_quote && (
        <Field label="From the PRD">
          <blockquote className="border-l-2 border-amber-flame pl-4 font-display italic text-ink-soft text-sm leading-relaxed">
            {node.source_quote}
          </blockquote>
        </Field>
      )}
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="eyebrow mb-2">{label}</p>
      {children}
    </div>
  )
}

function InlineText({
  value,
  onCommit,
  placeholder,
  className = '',
}: {
  value: string
  onCommit: (v: string) => void
  placeholder?: string
  className?: string
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(value)

  if (editing) {
    return (
      <input
        autoFocus
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={() => {
          setEditing(false)
          if (draft !== value) onCommit(draft)
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            ;(e.target as HTMLInputElement).blur()
          } else if (e.key === 'Escape') {
            setDraft(value)
            setEditing(false)
          }
        }}
        className={`${className} bg-paper-soft border-b border-amber-flame outline-none w-full px-1`}
      />
    )
  }

  return (
    <button
      onClick={() => {
        setDraft(value)
        setEditing(true)
      }}
      className={`${className} text-left w-full hover:bg-ink/5 px-1 cursor-text ${
        !value ? 'text-ink-faint italic' : ''
      }`}
    >
      {value || placeholder || '—'}
    </button>
  )
}

function InlineTextarea({
  value,
  onCommit,
  placeholder,
}: {
  value: string
  onCommit: (v: string) => void
  placeholder?: string
}) {
  const [draft, setDraft] = useState(value)
  return (
    <textarea
      value={draft}
      placeholder={placeholder}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={() => {
        if (draft !== value) onCommit(draft)
      }}
      rows={Math.max(2, draft.split('\n').length)}
      className="field font-body text-sm resize-none leading-relaxed"
    />
  )
}

function PriorityPicker({
  value,
  onChange,
}: {
  value: Requirement['priority']
  onChange: (v: Requirement['priority']) => void
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value as Requirement['priority'])}
      className={`pill cursor-pointer ${pillClass(value)} bg-transparent`}
    >
      {PRIORITIES.map((p) => (
        <option key={p} value={p}>
          {p}
        </option>
      ))}
    </select>
  )
}

function SizePicker({
  value,
  onChange,
}: {
  value: Requirement['size']
  onChange: (v: Requirement['size']) => void
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value as Requirement['size'])}
      className="font-mono text-xs bg-paper border border-ink/20 px-2 py-1 hover:border-ink cursor-pointer transition-colors"
    >
      {SIZES.map((s) => (
        <option key={s} value={s}>
          {s}
        </option>
      ))}
    </select>
  )
}

function pillClass(p: Requirement['priority']) {
  switch (p) {
    case 'Highest':
      return 'pill-highest'
    case 'High':
      return 'pill-high'
    case 'Medium':
      return 'pill-medium'
    case 'Low':
      return 'pill-low'
    case 'Lowest':
      return 'pill-lowest'
  }
}
