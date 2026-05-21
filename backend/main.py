"""
FastAPI app — REST endpoints for the PRD-to-Jira pipeline.

Endpoints:
  POST /api/ingest/file        — upload a PRD file, get back a session_id + RequirementSet
  POST /api/ingest/confluence  — same but from a Confluence URL
  GET  /api/session/{id}       — fetch current state of a session
  POST /api/session/{id}/edit  — apply a natural-language edit instruction
  PUT  /api/session/{id}/requirement/{rid}  — direct edit a field (table editing)
  POST /api/session/{id}/push  — push the current set to Jira
  POST /api/session/{id}/resync — re-ingest and diff against the pushed state

Session state is in-memory for hackathon simplicity. Production would persist.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.classifier import classify_prd, plan_edits
from backend.classifier.diff import diff_sets
from backend.classifier.editor_apply import apply_edit_plan
from backend.ingestion import ingest_confluence_url, ingest_file
from backend.jira_client import JiraClient, push_requirement_set
from backend.models import (
    EDITABLE_FIELDS_PUBLIC,
    JiraPushConfig,
    Priority,
    RequirementSet,
    Size,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

app = FastAPI(title="PRD to Jira", version="0.1.0")

# Permissive CORS for hackathon; tighten for prod.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# In-memory session store
# ---------------------------------------------------------------------------

class Session(BaseModel):
    id: str
    current: RequirementSet
    last_pushed: Optional[RequirementSet] = None
    activity_log: list[str] = []


SESSIONS: dict[str, Session] = {}


def _get_session(session_id: str) -> Session:
    s = SESSIONS.get(session_id)
    if not s:
        raise HTTPException(404, f"Session {session_id} not found")
    return s


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------

@app.post("/api/ingest/file")
async def ingest_file_endpoint(file: UploadFile = File(...)):
    content = await file.read()
    try:
        prd = ingest_file(file.filename or "upload", content)
    except Exception as exc:
        raise HTTPException(400, str(exc))

    rs = classify_prd(prd.text, prd_title=prd.title, prd_source=prd.source)
    session = _create_session(rs)
    return {"session_id": session.id, "requirement_set": rs.model_dump(mode="json")}


class ConfluenceIngestBody(BaseModel):
    url: str


@app.post("/api/ingest/confluence")
async def ingest_confluence_endpoint(body: ConfluenceIngestBody):
    try:
        prd = ingest_confluence_url(body.url)
    except Exception as exc:
        raise HTTPException(400, str(exc))

    rs = classify_prd(prd.text, prd_title=prd.title, prd_source=prd.source)
    session = _create_session(rs)
    return {"session_id": session.id, "requirement_set": rs.model_dump(mode="json")}


def _create_session(rs: RequirementSet) -> Session:
    sid = str(uuid.uuid4())
    session = Session(id=sid, current=rs, activity_log=[
        f"Ingested PRD '{rs.prd_title}' from {rs.prd_source} — "
        f"{len(rs.requirements)} requirements extracted."
    ])
    SESSIONS[sid] = session
    return session


# ---------------------------------------------------------------------------
# Session inspection
# ---------------------------------------------------------------------------

@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    s = _get_session(session_id)
    return {
        "session_id": s.id,
        "requirement_set": s.current.model_dump(mode="json"),
        "activity_log": s.activity_log,
        "has_pushed": s.last_pushed is not None,
    }


# ---------------------------------------------------------------------------
# Natural-language edit
# ---------------------------------------------------------------------------

class EditBody(BaseModel):
    instruction: str


@app.post("/api/session/{session_id}/edit")
def edit_session(session_id: str, body: EditBody):
    s = _get_session(session_id)
    plan = plan_edits(body.instruction, s.current)
    new_set, warnings = apply_edit_plan(s.current, plan)
    s.current = new_set
    log_line = f"Edit: {plan.summary}"
    if warnings:
        log_line += f" (warnings: {'; '.join(warnings)})"
    s.activity_log.append(log_line)
    return {
        "summary": plan.summary,
        "warnings": warnings,
        "requirement_set": s.current.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Direct field edit (table editing)
# ---------------------------------------------------------------------------

class FieldEditBody(BaseModel):
    field: str
    value: object


@app.put("/api/session/{session_id}/requirement/{rid}")
def edit_requirement_field(session_id: str, rid: str, body: FieldEditBody):
    s = _get_session(session_id)
    req = s.current.by_id(rid)
    if not req:
        raise HTTPException(404, f"Requirement {rid} not found")
    if body.field not in EDITABLE_FIELDS_PUBLIC:
        raise HTTPException(400, f"Field {body.field!r} not editable")

    value = body.value
    if body.field == "priority":
        try:
            value = Priority(value)
        except ValueError:
            raise HTTPException(400, f"Invalid priority: {value}")
    elif body.field == "size":
        try:
            value = Size(value)
        except ValueError:
            raise HTTPException(400, f"Invalid size: {value}")

    setattr(req, body.field, value)
    s.activity_log.append(f"Direct edit: {req.short()}.{body.field} = {value!r}")
    return {"requirement_set": s.current.model_dump(mode="json")}


# ---------------------------------------------------------------------------
# Jira push
# ---------------------------------------------------------------------------

class PushBody(BaseModel):
    project_key: str
    fix_version: str
    dry_run: bool = False


@app.post("/api/session/{session_id}/push")
def push_to_jira(session_id: str, body: PushBody):
    s = _get_session(session_id)
    config = JiraPushConfig(
        project_key=body.project_key,
        fix_version=body.fix_version,
        dry_run=body.dry_run,
    )
    try:
        result = push_requirement_set(s.current, config)
    except Exception as exc:
        log.exception("Push failed")
        raise HTTPException(500, f"Push failed: {exc}")

    s.last_pushed = s.current.model_copy(deep=True)
    s.activity_log.append(
        f"Pushed to Jira {body.project_key} / fixVersion {body.fix_version}: "
        f"{len(result.created)} created, {len(result.errors)} errors"
    )
    return {
        "result": result.model_dump(mode="json"),
        "requirement_set": s.current.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Re-sync (diff against last pushed state)
# ---------------------------------------------------------------------------

@app.post("/api/session/{session_id}/resync/file")
async def resync_file(session_id: str, file: UploadFile = File(...)):
    s = _get_session(session_id)
    if s.last_pushed is None:
        raise HTTPException(400, "Nothing has been pushed yet for this session.")

    content = await file.read()
    prd = ingest_file(file.filename or "upload", content)
    new_rs = classify_prd(prd.text, prd_title=prd.title, prd_source=prd.source)
    report = diff_sets(s.last_pushed, new_rs)
    return {
        "diff": report.model_dump(mode="json"),
        "candidate_set": new_rs.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "sessions": len(SESSIONS)}
