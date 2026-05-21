import { useState } from 'react'
import { FileText, Link2, Upload } from 'lucide-react'
import { ingestConfluence, ingestFile } from '../lib/api'
import type { RequirementSet } from '../lib/types'

interface Props {
  onIngested: (sessionId: string, set: RequirementSet) => void
}

export function IngestScreen({ onIngested }: Props) {
  const [mode, setMode] = useState<'file' | 'confluence'>('file')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confluenceUrl, setConfluenceUrl] = useState('')
  const [dragOver, setDragOver] = useState(false)

  async function handleFile(file: File) {
    setLoading(true)
    setError(null)
    try {
      const res = await ingestFile(file)
      onIngested(res.session_id, res.requirement_set)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to ingest file')
    } finally {
      setLoading(false)
    }
  }

  async function handleConfluence() {
    if (!confluenceUrl.trim()) return
    setLoading(true)
    setError(null)
    try {
      const res = await ingestConfluence(confluenceUrl.trim())
      onIngested(res.session_id, res.requirement_set)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to fetch Confluence page')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-8 py-16">
      {/* Editorial intro */}
      <div className="grid grid-cols-12 gap-8 mb-16">
        <div className="col-span-12 lg:col-span-8">
          <p className="eyebrow mb-6">Step 01 — Ingest</p>
          <h2 className="font-display text-5xl lg:text-6xl font-light leading-[1.05] tracking-tight">
            Hand us your <em className="font-normal italic text-amber-flame">PRD</em>.
            <br />
            We'll return a plan.
          </h2>
          <p className="mt-8 font-body text-base text-ink-soft max-w-xl leading-relaxed">
            Upload a document or point at a Confluence page. The agent reads
            carefully, separates what's actual work from background prose, and
            proposes a clean Epic → Story → Task hierarchy you can edit before
            anything touches Jira.
          </p>
        </div>
        <div className="hidden lg:flex col-span-4 items-start justify-end">
          <div className="font-mono text-[10px] uppercase tracking-widest text-ink-faint text-right">
            <p className="mb-2">— Average runtime —</p>
            <p className="font-display text-3xl text-ink font-light normal-case tracking-tight">
              ~30 sec
            </p>
          </div>
        </div>
      </div>

      <div className="rule-thick mb-8" />

      {/* Mode tabs */}
      <div className="flex items-center gap-1 mb-8">
        <button
          onClick={() => setMode('file')}
          className={`px-5 py-3 font-mono text-[11px] uppercase tracking-widest border-b-2 transition-colors ${
            mode === 'file'
              ? 'border-amber-flame text-ink'
              : 'border-transparent text-ink-mute hover:text-ink'
          }`}
        >
          <FileText className="w-3 h-3 inline mr-2" />
          Upload file
        </button>
        <button
          onClick={() => setMode('confluence')}
          className={`px-5 py-3 font-mono text-[11px] uppercase tracking-widest border-b-2 transition-colors ${
            mode === 'confluence'
              ? 'border-amber-flame text-ink'
              : 'border-transparent text-ink-mute hover:text-ink'
          }`}
        >
          <Link2 className="w-3 h-3 inline mr-2" />
          From Confluence
        </button>
      </div>

      {/* Body */}
      {mode === 'file' && (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            const file = e.dataTransfer.files?.[0]
            if (file) handleFile(file)
          }}
          className={`border-2 border-dashed ${
            dragOver ? 'border-amber-flame bg-amber-flame/5' : 'border-ink/20'
          } p-16 text-center transition-colors`}
        >
          <Upload className="w-8 h-8 mx-auto text-ink-mute mb-6" />
          <p className="font-display text-2xl mb-2 font-light">
            Drop a PRD here
          </p>
          <p className="font-mono text-[11px] uppercase tracking-widest text-ink-mute mb-8">
            .md · .txt · .docx · .pdf
          </p>
          <label className="btn-primary cursor-pointer">
            <input
              type="file"
              className="hidden"
              accept=".md,.markdown,.txt,.docx,.pdf"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) handleFile(file)
              }}
            />
            Choose file
          </label>
        </div>
      )}

      {mode === 'confluence' && (
        <div className="editorial-card p-10">
          <label className="block">
            <span className="eyebrow block mb-3">Confluence page URL</span>
            <input
              type="url"
              value={confluenceUrl}
              onChange={(e) => setConfluenceUrl(e.target.value)}
              placeholder="https://yourorg.atlassian.net/wiki/spaces/PROD/pages/12345/My+PRD"
              className="field font-mono text-xs"
              onKeyDown={(e) => {
                if (e.key === 'Enter') handleConfluence()
              }}
            />
          </label>
          <div className="mt-6 flex items-center justify-between">
            <p className="font-mono text-[10px] uppercase tracking-widest text-ink-faint">
              Requires CONFLUENCE_* env vars on backend
            </p>
            <button
              onClick={handleConfluence}
              disabled={!confluenceUrl.trim() || loading}
              className="btn-primary"
            >
              Fetch & parse
            </button>
          </div>
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div className="mt-8 editorial-card p-8 flex items-center justify-between">
          <div>
            <p className="eyebrow mb-2">Working</p>
            <p className="font-display text-xl font-light">
              Reading the document, identifying requirements…
            </p>
          </div>
          <div className="dot-pulse text-amber-flame">
            <span></span>
            <span></span>
            <span></span>
          </div>
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="mt-8 border-l-4 border-signal-stop bg-signal-stop/5 p-6">
          <p className="eyebrow text-signal-stop mb-2">Error</p>
          <p className="font-body text-sm text-ink-soft">{error}</p>
        </div>
      )}
    </div>
  )
}
