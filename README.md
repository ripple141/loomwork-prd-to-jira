# Loomwork — PRD to Jira

An AI agent that turns a Product Requirements Document into a structured Jira
plan: epics, stories, and tasks with assignees, priorities, sizes, dependencies,
and a fixVersion-filtered kanban — all reviewable and editable before anything
is created in Jira.

Built as a hackathon project by a TPM, for TPMs.

---

## What it does

```
┌─────────┐    ┌──────────┐    ┌────────────┐    ┌──────────┐    ┌────────┐
│  PRD    │───▶│ Classify │───▶│ Review &   │───▶│ Push to  │───▶│ Kanban │
│ (file or│    │ with     │    │ refine     │    │ Jira     │    │ board  │
│ Conf.)  │    │ Claude   │    │ (table+NL) │    │ + fixVer │    │        │
└─────────┘    └──────────┘    └────────────┘    └──────────┘    └────────┘
```

1. **Ingest** a PRD — `.md`, `.txt`, `.docx`, `.pdf`, or a Confluence URL.
2. **Classify** with Claude Opus 4.7: epics (uplevelled OKRs / functional areas),
   stories (engineering requirements with explicit definition of done), and
   tasks (concrete pieces of work under stories). The classifier also infers
   priority, size, assignee suggestions, and cross-item dependencies from the
   PRD's prose.
3. **Review & refine** in a hierarchical table. Edit fields directly, or tell
   the agent in plain English: *"merge the two payment stories"*, *"reassign
   all auth tasks to Priya"*, *"this should be a task under Story 4 instead
   of its own story"*.
4. **Push to Jira** with one click. The app creates the fixVersion if needed,
   then creates epics, stories under epics, sub-tasks under stories, and wires
   up dependencies via "blocks" issue links.
5. **Track** on a board view filtered by your fixVersion, with deep links into
   Jira.

## Architecture

```
prd-to-jira/
├── backend/                  FastAPI service
│   ├── main.py               REST endpoints
│   ├── models.py             Pydantic schemas (the data contract)
│   ├── ingestion/            File + Confluence PRD parsers
│   ├── classifier/           Claude calls + edit-plan applier + diff engine
│   │   ├── __init__.py       classify_prd() and plan_edits()
│   │   ├── editor_apply.py   apply_edit_plan() — pure mutation logic
│   │   └── diff.py           diff_sets() for re-sync
│   ├── jira_client/          Jira Cloud REST client + push orchestration
│   ├── prompts/              System prompts (versioned, tunable)
│   └── tests/                Unit tests
├── frontend/                 React + Vite + Tailwind UI
│   ├── src/components/       IngestScreen, ReviewScreen, RequirementsTable,
│   │                         ChatPanel, PushDialog, KanbanScreen, Header
│   └── src/lib/              API client + shared TypeScript types
├── sample_prds/              Demo content (mobile checkout v2)
├── docker-compose.yml        One command to run everything
└── .env.example              Required environment variables
```

### Why these choices

- **Claude Opus 4.7 for classification** — the cost of a wrong epic/story
  hierarchy is high (the user has to fix it), and Opus is currently the best
  at structured extraction from messy long-form prose. The classifier is the
  single most important call in the pipeline.
- **Tool-use (forced) for structured output** — instead of asking Claude to
  return JSON in prose and parsing it, we define a `submit_requirements` tool
  with a strict JSON Schema and force the model to call it. This eliminates
  the entire class of "but it returned text instead of JSON" failures.
- **Local UUID ids + separate `jira_key` field** — requirements have stable
  identity inside the app before they exist in Jira. After push, each gets
  a `jira_key` populated. The diff engine for re-sync uses fuzzy title match
  rather than ids (since a re-run produces new ids).
- **In-memory session store** — fine for a hackathon, single-user demo. Swap
  for Redis or Postgres for multi-user.

## Setup

### Requirements

- Python 3.10+
- Node 20+
- An Anthropic API key
- A Jira Cloud project with an API token
- (Optional) Confluence Cloud access if you want to ingest from a Confluence URL

### Local development (no Docker)

```bash
# 1. Clone and create your env file
cp .env.example .env
# Fill in ANTHROPIC_API_KEY, JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN, etc.

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd ..
uvicorn backend.main:app --reload

# 3. Frontend (in a new terminal)
cd frontend
npm install
npm run dev
```

Visit http://localhost:5173.

### Docker

```bash
cp .env.example .env  # fill it in
docker compose up
```

## Environment variables

```
ANTHROPIC_API_KEY      Required. Get one at console.anthropic.com.
JIRA_BASE_URL          e.g. https://yourorg.atlassian.net
JIRA_EMAIL             The email tied to your Atlassian account
JIRA_API_TOKEN         https://id.atlassian.com/manage-profile/security/api-tokens
CONFLUENCE_BASE_URL    Optional. Usually the same as JIRA_BASE_URL.
CONFLUENCE_EMAIL       Optional.
CONFLUENCE_API_TOKEN   Optional. Often the same as your Jira token.
LOG_LEVEL              Defaults to INFO. Set DEBUG for verbose tracing.
```

## API reference

All routes are JSON unless otherwise noted.

| Method | Path                                            | Purpose |
|--------|-------------------------------------------------|---------|
| POST   | `/api/ingest/file`                              | Multipart upload; returns `session_id` + initial `requirement_set` |
| POST   | `/api/ingest/confluence`                        | Body: `{url}`; same response shape |
| GET    | `/api/session/{id}`                             | Get current session state and activity log |
| POST   | `/api/session/{id}/edit`                        | Body: `{instruction}`; natural-language edit |
| PUT    | `/api/session/{id}/requirement/{rid}`           | Body: `{field, value}`; direct field edit |
| POST   | `/api/session/{id}/push`                        | Body: `{project_key, fix_version, dry_run?}`; creates issues |
| POST   | `/api/session/{id}/resync/file`                 | Multipart re-upload; returns diff vs last push |
| GET    | `/api/health`                                   | Liveness |

## Testing

```bash
cd backend
python -m tests.test_editor_apply
```

The edit-applier tests cover update, delete-cascade, merge-with-children,
reparent validation, and unknown-field protection — no external services needed.

## Demo script

See [DEMO.md](./DEMO.md) for a 3-minute walkthrough you can read off during
the hackathon presentation.

## Known limitations & next steps

- **Single-user, in-memory sessions.** Restarting the backend loses state. For
  a team tool, persist sessions to a database.
- **Direct re-sync UI not wired into the frontend.** The backend endpoint
  works (`POST /api/session/{id}/resync/file`); the diff panel is a future
  iteration.
- **Sub-task naming.** Some Jira projects use "Sub-task", others "Subtask".
  If your project uses something different, edit `ISSUE_TYPE_MAP` in
  `backend/jira_client/__init__.py`.
- **Assignee lookup.** The classifier suggests assignees as free-text strings.
  For real assignment, you'd resolve those to Atlassian accountIds via the
  Jira user search API.
- **Team-managed vs company-managed Jira projects.** Epic-link semantics
  differ; the code uses the modern `parent.key` approach which works for
  team-managed and newer company-managed projects.

## License

MIT — do whatever you want with this. Built for the hackathon, share freely.
