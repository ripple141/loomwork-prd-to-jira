"""
PRD classifier — calls Claude with a structured-output tool and returns a RequirementSet.

Uses tool-use to force the model to return JSON matching our schema. This is more
reliable than asking for JSON in prose and parsing.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from anthropic import Anthropic

from backend.models import (
    EditAction,
    EditPlan,
    ItemType,
    Priority,
    Requirement,
    RequirementSet,
    Size,
)
from backend.prompts import (
    CLASSIFIER_SYSTEM_PROMPT,
    CLASSIFIER_USER_PROMPT_TEMPLATE,
    EDITOR_SYSTEM_PROMPT,
)

log = logging.getLogger(__name__)

# Use Opus 4.7 — the classifier is the highest-stakes call in the pipeline.
# Edit-planner can run on a cheaper model later if needed.
CLASSIFIER_MODEL = "claude-opus-4-7"
EDITOR_MODEL = "claude-opus-4-7"


# ---------------------------------------------------------------------------
# Tool schemas
# ---------------------------------------------------------------------------

SUBMIT_REQUIREMENTS_TOOL = {
    "name": "submit_requirements",
    "description": (
        "Submit the extracted work breakdown structure. Call this exactly once "
        "with all epics, stories, and tasks you've identified."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "notes": {
                "type": "string",
                "description": (
                    "Optional commentary about ambiguities, assumptions, or things "
                    "the reviewer should double-check."
                ),
            },
            "requirements": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "local_id": {
                            "type": "string",
                            "description": "Stable id like 'epic-1', 'story-1.2', 'task-1.2.3'.",
                        },
                        "type": {"type": "string", "enum": ["Epic", "Story", "Task"]},
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "definition_of_done": {
                            "type": "string",
                            "description": "Required for stories. May start with '[Inferred] '.",
                        },
                        "parent_local_id": {
                            "type": "string",
                            "description": "local_id of parent epic (for stories) or story (for tasks). Omit for epics.",
                        },
                        "priority": {
                            "type": "string",
                            "enum": ["Lowest", "Low", "Medium", "High", "Highest"],
                        },
                        "size": {
                            "type": "string",
                            "enum": ["XS", "S", "M", "L", "XL", "?"],
                        },
                        "assignee": {"type": "string"},
                        "assignee_rationale": {"type": "string"},
                        "dependency_local_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "local_ids of other requirements this one is blocked by.",
                        },
                        "dependency_notes": {"type": "string"},
                        "source_quote": {"type": "string"},
                    },
                    "required": ["local_id", "type", "title", "description"],
                },
            },
        },
        "required": ["requirements"],
    },
}


SUBMIT_EDIT_PLAN_TOOL = {
    "name": "submit_edit_plan",
    "description": "Submit the structured list of edits to apply to the requirement set.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {
                "type": "string",
                "description": "One-sentence human-readable summary for the activity log.",
            },
            "actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "op": {
                            "type": "string",
                            "enum": [
                                "update_field",
                                "add_requirement",
                                "delete_requirement",
                                "reparent",
                                "add_dependency",
                                "remove_dependency",
                                "merge",
                                "split",
                            ],
                        },
                        "target_id": {"type": "string"},
                        "payload": {"type": "object"},
                        "rationale": {"type": "string"},
                    },
                    "required": ["op"],
                },
            },
        },
        "required": ["summary", "actions"],
    },
}


# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

def classify_prd(
    prd_text: str,
    prd_title: str = "Untitled PRD",
    prd_source: Optional[str] = None,
    client: Optional[Anthropic] = None,
) -> RequirementSet:
    """
    Run the PRD through Claude and return a structured RequirementSet.

    The model is forced to call the `submit_requirements` tool, so we
    always get back schema-conformant JSON.
    """
    client = client or Anthropic()

    user_prompt = CLASSIFIER_USER_PROMPT_TEMPLATE.format(
        prd_title=prd_title, prd_text=prd_text
    )

    log.info("Classifying PRD: %s (%d chars)", prd_title, len(prd_text))
    response = client.messages.create(
        model=CLASSIFIER_MODEL,
        max_tokens=16000,
        system=CLASSIFIER_SYSTEM_PROMPT,
        tools=[SUBMIT_REQUIREMENTS_TOOL],
        tool_choice={"type": "tool", "name": "submit_requirements"},
        messages=[{"role": "user", "content": user_prompt}],
    )

    # Extract the tool_use block — should be exactly one.
    tool_blocks = [b for b in response.content if b.type == "tool_use"]
    if not tool_blocks:
        raise RuntimeError(
            "Classifier did not return a tool_use block. Response: "
            f"{response.content!r}"
        )

    payload = tool_blocks[0].input
    return _build_requirement_set(
        payload, prd_title=prd_title, prd_source=prd_source
    )


def _build_requirement_set(
    payload: dict, prd_title: str, prd_source: Optional[str]
) -> RequirementSet:
    """Translate the tool-use payload into Requirement objects with stable UUIDs."""
    raw_items = payload.get("requirements", [])

    # First pass: create Requirement objects, build local_id -> uuid map.
    local_to_uuid: dict[str, str] = {}
    drafts: list[tuple[dict, Requirement]] = []
    for item in raw_items:
        req = Requirement(
            type=ItemType(item["type"]),
            title=item["title"].strip(),
            description=item.get("description", "").strip(),
            definition_of_done=_clean(item.get("definition_of_done")),
            assignee=_clean(item.get("assignee")),
            assignee_rationale=_clean(item.get("assignee_rationale")),
            priority=_safe_enum(Priority, item.get("priority"), Priority.MEDIUM),
            size=_safe_enum(Size, item.get("size"), Size.UNKNOWN),
            dependency_notes=_clean(item.get("dependency_notes")),
            source_quote=_clean(item.get("source_quote")),
        )
        local_to_uuid[item["local_id"]] = req.id
        drafts.append((item, req))

    # Second pass: resolve parent_local_id and dependency_local_ids to UUIDs.
    requirements: list[Requirement] = []
    for raw, req in drafts:
        parent_local = raw.get("parent_local_id")
        if parent_local:
            req.parent_id = local_to_uuid.get(parent_local)
            if req.parent_id is None:
                log.warning(
                    "Unknown parent_local_id %r on %r — leaving unparented",
                    parent_local, raw.get("local_id"),
                )

        for dep_local in raw.get("dependency_local_ids", []) or []:
            dep_uuid = local_to_uuid.get(dep_local)
            if dep_uuid:
                req.dependency_ids.append(dep_uuid)
            else:
                log.warning(
                    "Unknown dependency_local_id %r on %r — dropping",
                    dep_local, raw.get("local_id"),
                )

        requirements.append(req)

    return RequirementSet(
        requirements=requirements,
        prd_title=prd_title,
        prd_source=prd_source,
        notes=_clean(payload.get("notes")),
    )


# ---------------------------------------------------------------------------
# Natural-language edit planner
# ---------------------------------------------------------------------------

def plan_edits(
    instruction: str,
    current_set: RequirementSet,
    client: Optional[Anthropic] = None,
) -> EditPlan:
    """
    Translate a natural-language instruction into a structured EditPlan.

    The plan is then applied by `apply_edit_plan` in editor_apply.py.
    """
    client = client or Anthropic()

    state_json = json.dumps(
        [_compact_for_editor(r) for r in current_set.requirements], indent=2
    )

    user_prompt = (
        f"Current requirement set:\n```json\n{state_json}\n```\n\n"
        f"User instruction:\n{instruction.strip()}\n\n"
        "Produce the edit plan now via submit_edit_plan."
    )

    response = client.messages.create(
        model=EDITOR_MODEL,
        max_tokens=4000,
        system=EDITOR_SYSTEM_PROMPT,
        tools=[SUBMIT_EDIT_PLAN_TOOL],
        tool_choice={"type": "tool", "name": "submit_edit_plan"},
        messages=[{"role": "user", "content": user_prompt}],
    )

    tool_blocks = [b for b in response.content if b.type == "tool_use"]
    if not tool_blocks:
        raise RuntimeError(
            f"Editor did not return a tool_use block. Response: {response.content!r}"
        )

    data = tool_blocks[0].input
    return EditPlan(
        summary=data.get("summary", ""),
        actions=[EditAction(**a) for a in data.get("actions", [])],
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    s = s.strip()
    return s or None


def _safe_enum(enum_cls, value, default):
    if value is None:
        return default
    try:
        return enum_cls(value)
    except ValueError:
        log.warning("Invalid %s value %r — using default %s", enum_cls.__name__, value, default)
        return default


def _compact_for_editor(r: Requirement) -> dict:
    """Trim a Requirement to the fields the editor needs to reason about."""
    return {
        "id": r.id,
        "type": r.type.value,
        "title": r.title,
        "parent_id": r.parent_id,
        "assignee": r.assignee,
        "priority": r.priority.value,
        "size": r.size.value,
        "dependency_ids": r.dependency_ids,
    }
