# Demo script

3 minutes. Read this before standing up.

---

## Setup (pre-demo)

- Backend running (`uvicorn backend.main:app --reload`)
- Frontend open at http://localhost:5173
- A test Jira project ready (e.g. `DEMO`)
- `sample_prds/mobile_checkout_v2.md` ready to drag in
- Two browser tabs: this app + your Jira board (`/jira/software/projects/DEMO/boards`)

## Beat 1 — The problem (20 sec)

> "I'm a TPM. Every release cycle I get a PRD that's ten pages of prose, and
> I spend two days turning it into Jira tickets — reading line by line,
> deciding what's an epic vs a story vs a task, who owns it, what blocks what.
> Engineers wait. Tickets are inconsistent. So I built Loomwork."

## Beat 2 — Ingest (30 sec)

> "Here's a real PRD for Mobile Checkout v2. Ten pages, three workstreams,
> a bunch of dependencies buried in the prose."

- Drag `sample_prds/mobile_checkout_v2.md` onto the upload area
- "Behind the scenes, Claude Opus 4.7 is reading the doc. It's deciding what's
  actual work versus background context, and classifying each piece into the
  Epic/Story/Task hierarchy with a forced tool-call so I always get clean
  structured output."

## Beat 3 — The review table (45 sec)

When the table appears:

> "Three epics, eight stories, fourteen tasks. Each one has a suggested
> assignee — see this rationale here? Claude inferred 'Backend Engineer
> (payments)' because the PRD talks about token exchange. Each has a priority,
> a t-shirt size, and where the PRD specified dependencies, they're linked."

- Click "+ Detail" on a story to show the source quote
- "Every requirement points back to the line in the PRD it came from — full
  traceability."

## Beat 4 — Editing (60 sec — this is the wow moment)

> "Now I review. Let me make a change directly first."

- Click a priority pill, change Medium → Highest
- "Inline edit, optimistic update, saved."

> "But for bigger changes I just talk to the agent."

- Type in the chat: *"Merge the Apple Pay and Google Pay stories into one
  Wallets story, keep both sets of tasks under it."*
- "Claude reads the current state, plans a structured edit, and applies it
  in one shot. Notice the activity log on the right — every change is
  recorded with a rationale."

## Beat 5 — Push to Jira (45 sec)

> "When the table looks right, one button."

- Click "Accept & push to Jira"
- Enter project key + fixVersion (e.g. `DEMO`, `2026.Q3`)
- "It's creating the fixVersion, then epics, then stories with parent links
  to those epics, then sub-tasks under the stories, and finally wiring up
  every dependency as a 'blocks' link in Jira."

## Beat 6 — The board + Jira (20 sec)

When the kanban appears:

> "Here's the board view, filtered by fixVersion. Each epic is a swimlane.
> All new items start in To Do."

- Click "Open in Jira"
- Show the actual Jira board, point at one parent-link chain
- "Real tickets. Real hierarchy. Real fixVersion. This is what I'd have
  spent two days on."

## Beat 7 — Close (10 sec)

> "PRD in, plan out, no manual ticket-typing. Built in a hackathon with
> Claude. Repo's on my GitHub — `loomwork`."

---

## Backup talking points

If a judge asks about…

- **"What if the classifier gets it wrong?"** That's exactly why there's a
  review step. The agent's first pass is a strong starting point, not the
  final word. The whole point of the natural-language editor is fast
  correction without leaving the flow.
- **"Why not just use Jira's built-in AI?"** Jira's AI generates a single
  ticket at a time. The hard part is the *hierarchy* and *dependencies* —
  understanding that a Story belongs under a specific Epic and depends on
  another Story that hasn't been created yet. That requires reading the
  whole document.
- **"Can it re-sync if the PRD changes?"** Yes — there's a backend endpoint
  that diffs a new ingestion against the last pushed state. The UI for that
  is post-hackathon work.
- **"What about hallucinated requirements?"** Every requirement has a
  `source_quote` field — the exact line(s) from the PRD that justify it.
  Reviewers can verify in one glance.
