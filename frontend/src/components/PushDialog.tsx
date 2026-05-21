import { useState } from 'react'
import { Rocket, X } from 'lucide-react'

interface Props {
  onCancel: () => void
  onConfirm: (projectKey: string, fixVersion: string) => Promise<void>
}

export function PushDialog({ onCancel, onConfirm }: Props) {
  const [projectKey, setProjectKey] = useState('')
  const [fixVersion, setFixVersion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit() {
    if (!projectKey.trim() || !fixVersion.trim()) return
    setBusy(true)
    setError(null)
    try {
      await onConfirm(projectKey.trim().toUpperCase(), fixVersion.trim())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Push failed')
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 backdrop-blur-sm"
      onClick={onCancel}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-paper border border-ink/20 w-full max-w-lg mx-4 shadow-2xl"
      >
        {/* Header */}
        <div className="px-8 py-6 border-b border-ink/10 flex items-start justify-between">
          <div>
            <p className="eyebrow mb-2">Final step</p>
            <h3 className="font-display text-2xl font-light leading-tight">
              Push to Jira
            </h3>
          </div>
          <button
            onClick={onCancel}
            className="text-ink-mute hover:text-ink transition-colors"
            aria-label="Close"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="px-8 py-6 space-y-5">
          <label className="block">
            <span className="eyebrow block mb-2">Project key</span>
            <input
              value={projectKey}
              onChange={(e) => setProjectKey(e.target.value)}
              placeholder="PROJ"
              className="field font-mono text-sm uppercase tracking-wider"
              disabled={busy}
              autoFocus
            />
            <p className="font-mono text-[10px] uppercase tracking-widest text-ink-faint mt-2">
              The key from your Jira project, e.g. PROJ or MOB
            </p>
          </label>

          <label className="block">
            <span className="eyebrow block mb-2">Fix version</span>
            <input
              value={fixVersion}
              onChange={(e) => setFixVersion(e.target.value)}
              placeholder="2026.Q3"
              className="field font-mono text-sm"
              disabled={busy}
              onKeyDown={(e) => {
                if (e.key === 'Enter') submit()
              }}
            />
            <p className="font-mono text-[10px] uppercase tracking-widest text-ink-faint mt-2">
              All created issues will be tagged. Created automatically if it doesn't exist.
            </p>
          </label>

          {error && (
            <div className="border-l-4 border-signal-stop bg-signal-stop/5 p-4">
              <p className="eyebrow text-signal-stop mb-1">Error</p>
              <p className="font-body text-sm text-ink-soft break-words">{error}</p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-8 py-5 border-t border-ink/10 flex items-center justify-between bg-paper-soft">
          <p className="font-mono text-[10px] uppercase tracking-widest text-ink-faint">
            Requires JIRA_* env vars
          </p>
          <div className="flex gap-3">
            <button onClick={onCancel} className="btn-ghost" disabled={busy}>
              Cancel
            </button>
            <button
              onClick={submit}
              disabled={busy || !projectKey.trim() || !fixVersion.trim()}
              className="btn-primary"
            >
              {busy ? (
                <>
                  <span className="dot-pulse text-paper">
                    <span></span>
                    <span></span>
                    <span></span>
                  </span>
                  Creating…
                </>
              ) : (
                <>
                  <Rocket className="w-3 h-3" />
                  Create in Jira
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
