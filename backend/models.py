"""
Shared Pydantic models for the PRD-to-Jira pipeline.

These types are the contract between the classifier, the review API,
the diff engine, and the Jira client. Keep this file dependency-light.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Priority(str, Enum):
    LOWEST = "Lowest"
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    HIGHEST = "Highest"


class Size(str, Enum):
    """T-shirt sizing for scope. Maps to story points downstream if needed."""
    XS = "XS"
    S = "S"
    M = "M"
    L = "L"
    XL = "XL"
    UNKNOWN = "?"


class ItemType(str, Enum):
    EPIC = "Epic"
    STORY = "Story"
    TASK = "Task"


# ---------------------------------------------------------------------------
# Core requirement node
# ---------------------------------------------------------------------------

class Requirement(BaseModel):
    """
    A single node in the Epic > Story > Task hierarchy.

    `id` is a stable local UUID used for in-app references (dependencies,
    parent/child links, diffs). `jira_key` is populated only after the
    item has been pushed to Jira.
    """
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: ItemType
    title: str
    description: str = ""
    definition_of_done: Optional[str] = None  # primarily for stories
    parent_id: Optional[str] = None           # epic_id for stories, story_id for tasks
    assignee: Optional[str] = None            # display name or email; Claude's suggestion
    assignee_rationale: Optional[str] = None  # why Claude suggested this person
    priority: Priority = Priority.MEDIUM
    size: Size = Size.UNKNOWN
    dependency_ids: list[str] = Field(default_factory=list)  # local ids of blockers
    dependency_notes: Optional[str] = None    # free-text if deps couldn't be resolved
    source_quote: Optional[str] = None        # the PRD line(s) this came from
    jira_key: Optional[str] = None            # set after Jira creation, e.g. "PROJ-123"

    def short(self) -> str:
        return f"[{self.type.value}] {self.title}"


class RequirementSet(BaseModel):
    """The full parsed output for one PRD ingestion."""
    requirements: list[Requirement] = Field(default_factory=list)
    prd_title: Optional[str] = None
    prd_source: Optional[str] = None  # "upload:my_prd.md" or "confluence:<page_id>"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None  # any commentary from Claude about ambiguities

    def by_id(self, rid: str) -> Optional[Requirement]:
        return next((r for r in self.requirements if r.id == rid), None)

    def children_of(self, rid: str) -> list[Requirement]:
        return [r for r in self.requirements if r.parent_id == rid]

    def epics(self) -> list[Requirement]:
        return [r for r in self.requirements if r.type == ItemType.EPIC]


# ---------------------------------------------------------------------------
# Iteration / edit operations
# ---------------------------------------------------------------------------

class EditAction(BaseModel):
    """
    A single mutation the agent should apply to a RequirementSet.

    Used by the natural-language edit endpoint: Claude returns a list of
    these, the backend applies them, and the frontend re-renders.
    """
    op: Literal[
        "update_field",
        "add_requirement",
        "delete_requirement",
        "reparent",
        "add_dependency",
        "remove_dependency",
        "merge",
        "split",
    ]
    target_id: Optional[str] = None
    payload: dict = Field(default_factory=dict)
    rationale: Optional[str] = None  # for the UI activity log


class EditPlan(BaseModel):
    """What Claude returns when interpreting a natural-language edit."""
    actions: list[EditAction]
    summary: str  # human-readable: "Merged stories 2 and 3, reassigned X to Y"


# ---------------------------------------------------------------------------
# Jira push
# ---------------------------------------------------------------------------

class JiraPushConfig(BaseModel):
    project_key: str
    fix_version: str
    create_fix_version_if_missing: bool = True
    dry_run: bool = False


class JiraPushResult(BaseModel):
    created: list[dict]   # [{local_id, jira_key, type, title}]
    skipped: list[dict]   # [{local_id, reason}]
    errors: list[dict]    # [{local_id, error}]
    board_url: Optional[str] = None


# ---------------------------------------------------------------------------
# Diff / re-sync
# ---------------------------------------------------------------------------

class DiffEntry(BaseModel):
    kind: Literal["added", "removed", "modified"]
    requirement: Requirement
    changes: dict = Field(default_factory=dict)  # field -> {"old": x, "new": y}


class DiffReport(BaseModel):
    added: list[DiffEntry] = Field(default_factory=list)
    removed: list[DiffEntry] = Field(default_factory=list)
    modified: list[DiffEntry] = Field(default_factory=list)

    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.modified)


# Fields that the REST API allows direct (table) editing on.
EDITABLE_FIELDS_PUBLIC = {
    "title",
    "description",
    "definition_of_done",
    "assignee",
    "priority",
    "size",
    "dependency_notes",
}
