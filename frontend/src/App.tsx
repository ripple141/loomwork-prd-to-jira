import { useState } from 'react'
import { Header } from './components/Header'
import { IngestScreen } from './components/IngestScreen'
import { ReviewScreen } from './components/ReviewScreen'
import { KanbanScreen } from './components/KanbanScreen'
import type { PushResult, RequirementSet } from './lib/types'

type Phase =
  | { kind: 'ingest' }
  | { kind: 'review'; sessionId: string; set: RequirementSet }
  | { kind: 'kanban'; sessionId: string; set: RequirementSet; result: PushResult; fixVersion: string; projectKey: string }

export function App() {
  const [phase, setPhase] = useState<Phase>({ kind: 'ingest' })

  return (
    <div className="min-h-screen flex flex-col">
      <Header phase={phase.kind} onReset={() => setPhase({ kind: 'ingest' })} />

      <main className="flex-1">
        {phase.kind === 'ingest' && (
          <IngestScreen
            onIngested={(sessionId, set) =>
              setPhase({ kind: 'review', sessionId, set })
            }
          />
        )}
        {phase.kind === 'review' && (
          <ReviewScreen
            sessionId={phase.sessionId}
            initialSet={phase.set}
            onPushed={(result, finalSet, projectKey, fixVersion) =>
              setPhase({
                kind: 'kanban',
                sessionId: phase.sessionId,
                set: finalSet,
                result,
                fixVersion,
                projectKey,
              })
            }
          />
        )}
        {phase.kind === 'kanban' && (
          <KanbanScreen
            set={phase.set}
            result={phase.result}
            projectKey={phase.projectKey}
            fixVersion={phase.fixVersion}
          />
        )}
      </main>

      <footer className="mt-16 py-8 px-8 border-t border-ink/10">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <p className="font-mono text-[10px] uppercase tracking-widest text-ink-mute">
            Loomwork · A PRD-to-Jira agent
          </p>
          <p className="font-mono text-[10px] uppercase tracking-widest text-ink-faint">
            Built with Claude · Hackathon edition
          </p>
        </div>
      </footer>
    </div>
  )
}
