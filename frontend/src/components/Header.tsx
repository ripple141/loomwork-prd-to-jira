import { ArrowLeft } from 'lucide-react'

interface Props {
  phase: 'ingest' | 'review' | 'kanban'
  onReset: () => void
}

const STEPS: { key: Props['phase']; label: string; ordinal: string }[] = [
  { key: 'ingest', label: 'Ingest', ordinal: '01' },
  { key: 'review', label: 'Review & refine', ordinal: '02' },
  { key: 'kanban', label: 'Track', ordinal: '03' },
]

export function Header({ phase, onReset }: Props) {
  const currentIdx = STEPS.findIndex((s) => s.key === phase)

  return (
    <header className="border-b border-ink/15 bg-paper">
      <div className="max-w-7xl mx-auto px-8 py-6 flex items-center justify-between">
        <div className="flex items-baseline gap-4">
          <div>
            <h1 className="font-display text-2xl font-semibold tracking-tight leading-none">
              Loomwork
            </h1>
            <p className="eyebrow mt-1">A PRD becomes a plan.</p>
          </div>
        </div>

        <nav aria-label="Workflow steps" className="hidden md:flex items-center gap-8">
          {STEPS.map((step, i) => {
            const isActive = i === currentIdx
            const isDone = i < currentIdx
            return (
              <div key={step.key} className="flex items-center gap-3">
                <span
                  className={`font-mono text-[10px] tracking-widest ${
                    isActive
                      ? 'text-amber-flame'
                      : isDone
                      ? 'text-ink'
                      : 'text-ink-faint'
                  }`}
                >
                  {step.ordinal}
                </span>
                <span
                  className={`font-mono text-[11px] uppercase tracking-widest ${
                    isActive
                      ? 'text-ink'
                      : isDone
                      ? 'text-ink-mute'
                      : 'text-ink-faint'
                  }`}
                >
                  {step.label}
                </span>
                {i < STEPS.length - 1 && (
                  <span className="w-8 h-px bg-ink/20" aria-hidden />
                )}
              </div>
            )
          })}
        </nav>

        {phase !== 'ingest' && (
          <button onClick={onReset} className="btn-ghost">
            <ArrowLeft className="w-3 h-3" /> Start over
          </button>
        )}
      </div>
    </header>
  )
}
