import { useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'

interface LogEntry {
  kind: 'user' | 'agent' | 'system' | 'warning'
  text: string
}

interface Props {
  log: LogEntry[]
  busy: boolean
  onSubmit: (text: string) => void
}

const SUGGESTIONS = [
  'Merge the two payment integration stories',
  "Reassign every auth task to 'Backend Engineer (auth)'",
  'Add a story for analytics instrumentation under the wallets epic',
  'Mark anything launch-blocking as Highest',
]

export function ChatPanel({ log, busy, onSubmit }: Props) {
  const [draft, setDraft] = useState('')
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 99999, behavior: 'smooth' })
  }, [log, busy])

  function submit() {
    if (!draft.trim() || busy) return
    onSubmit(draft.trim())
    setDraft('')
  }

  return (
    <div className="flex flex-col h-[600px]">
      {/* Log */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
        {log.map((entry, i) => (
          <LogBubble key={i} entry={entry} />
        ))}
        {busy && (
          <div className="flex items-center gap-2 text-amber-flame">
            <span className="dot-pulse">
              <span></span>
              <span></span>
              <span></span>
            </span>
            <span className="font-mono text-[10px] uppercase tracking-widest text-ink-mute">
              Planning edits…
            </span>
          </div>
        )}
      </div>

      {/* Suggestions */}
      {log.length <= 2 && (
        <div className="px-5 py-3 border-t border-ink/10 space-y-1.5">
          <p className="eyebrow mb-1.5">Try</p>
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => onSubmit(s)}
              disabled={busy}
              className="block w-full text-left font-body text-xs text-ink-mute hover:text-amber-flame transition-colors"
            >
              <span className="text-ink-faint">→</span> {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="border-t border-ink/10 p-3 flex items-end gap-2">
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              submit()
            }
          }}
          placeholder="Tell the agent what to change…"
          rows={2}
          className="flex-1 field font-body text-sm resize-none"
          disabled={busy}
        />
        <button
          onClick={submit}
          disabled={busy || !draft.trim()}
          className="bg-ink text-paper p-2.5 hover:bg-amber-flame transition-colors disabled:opacity-30"
          aria-label="Send"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  )
}

function LogBubble({ entry }: { entry: LogEntry }) {
  if (entry.kind === 'system') {
    return (
      <div className="font-mono text-[10px] uppercase tracking-widest text-ink-faint border-l-2 border-ink/20 pl-3 py-1">
        {entry.text}
      </div>
    )
  }
  if (entry.kind === 'warning') {
    return (
      <div className="text-xs text-signal-warn border-l-2 border-signal-warn pl-3 py-1 font-mono">
        ⚠ {entry.text}
      </div>
    )
  }
  if (entry.kind === 'user') {
    return (
      <div className="text-right">
        <div className="inline-block bg-ink text-paper px-3 py-2 max-w-[85%] text-sm font-body text-left">
          {entry.text}
        </div>
      </div>
    )
  }
  // agent
  return (
    <div>
      <p className="eyebrow text-amber-flame mb-1">Agent</p>
      <p className="text-sm font-body text-ink-soft leading-relaxed">{entry.text}</p>
    </div>
  )
}
