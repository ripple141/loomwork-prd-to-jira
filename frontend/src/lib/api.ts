import type {
  DiffReport,
  PushResult,
  RequirementSet,
  SessionState,
} from './types'

const BASE = '/api'

async function jsonOrThrow<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`
    try {
      const body = await resp.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  return resp.json()
}

export async function ingestFile(file: File): Promise<{
  session_id: string
  requirement_set: RequirementSet
}> {
  const form = new FormData()
  form.append('file', file)
  const resp = await fetch(`${BASE}/ingest/file`, {
    method: 'POST',
    body: form,
  })
  return jsonOrThrow(resp)
}

export async function ingestConfluence(url: string) {
  const resp = await fetch(`${BASE}/ingest/confluence`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  })
  return jsonOrThrow<{ session_id: string; requirement_set: RequirementSet }>(resp)
}

export async function getSession(id: string): Promise<SessionState> {
  return jsonOrThrow(await fetch(`${BASE}/session/${id}`))
}

export async function applyEdit(id: string, instruction: string): Promise<{
  summary: string
  warnings: string[]
  requirement_set: RequirementSet
}> {
  const resp = await fetch(`${BASE}/session/${id}/edit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ instruction }),
  })
  return jsonOrThrow(resp)
}

export async function editField(
  sessionId: string,
  requirementId: string,
  field: string,
  value: unknown,
): Promise<{ requirement_set: RequirementSet }> {
  const resp = await fetch(
    `${BASE}/session/${sessionId}/requirement/${requirementId}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ field, value }),
    },
  )
  return jsonOrThrow(resp)
}

export async function pushToJira(
  sessionId: string,
  projectKey: string,
  fixVersion: string,
  dryRun = false,
): Promise<{ result: PushResult; requirement_set: RequirementSet }> {
  const resp = await fetch(`${BASE}/session/${sessionId}/push`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_key: projectKey,
      fix_version: fixVersion,
      dry_run: dryRun,
    }),
  })
  return jsonOrThrow(resp)
}

export async function resyncFile(
  sessionId: string,
  file: File,
): Promise<{ diff: DiffReport; candidate_set: RequirementSet }> {
  const form = new FormData()
  form.append('file', file)
  const resp = await fetch(`${BASE}/session/${sessionId}/resync/file`, {
    method: 'POST',
    body: form,
  })
  return jsonOrThrow(resp)
}
