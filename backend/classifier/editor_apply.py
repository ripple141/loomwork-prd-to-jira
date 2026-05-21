"""
Apply an EditPlan to a RequirementSet.

Pure function: takes (current_set, plan) -> (new_set, applied_actions, warnings).
Doesn't call Claude. Doesn't touch Jira. Easy to unit-test.
"""

from __future__ import annotations

import copy
import logging
from typing import Optional

from backend.models import (
    EditAction,
    EditPlan,
    ItemType,
    Priority,
    Requirement,
    RequirementSet,
    Size,
)

log = logging.getLogger(__name__)

# Fields that update_field is allowed to touch directly. Anything else has its
# own op (reparent, add_dependency, etc) for safety.
EDITABLE_FIELDS = {
    "title",
    "description",
    "definition_of_done",
    "assignee",
    "assignee_rationale",
    "priority",
    "size",
    "dependency_notes",
}


def apply_edit_plan(
    current: RequirementSet, plan: EditPlan
) -> tuple[RequirementSet, list[str]]:
    """
    Returns a new RequirementSet with the plan applied, plus a list of warnings.

    Never mutates `current`. Skips invalid actions with a warning rather than failing
    the whole plan — a hackathon demo shouldn't blow up because Claude got one ref wrong.
    """
    new_set = copy.deepcopy(current)
    warnings: list[str] = []

    for action in plan.actions:
        try:
            _apply_one(new_set, action, warnings)
        except Exception as exc:
            log.exception("Failed to apply action %s", action.op)
            warnings.append(f"Failed to apply {action.op}: {exc}")

    return new_set, warnings


def _apply_one(rs: RequirementSet, action: EditAction, warnings: list[str]) -> None:
    op = action.op
    payload = action.payload or {}

    if op == "update_field":
        _op_update_field(rs, action, warnings)
    elif op == "add_requirement":
        _op_add_requirement(rs, action, warnings)
    elif op == "delete_requirement":
        _op_delete(rs, action, warnings)
    elif op == "reparent":
        _op_reparent(rs, action, warnings)
    elif op == "add_dependency":
        _op_dep(rs, action, warnings, add=True)
    elif op == "remove_dependency":
        _op_dep(rs, action, warnings, add=False)
    elif op == "merge":
        _op_merge(rs, action, warnings)
    elif op == "split":
        _op_split(rs, action, warnings)
    else:
        warnings.append(f"Unknown op: {op}")


# ---------------------------------------------------------------------------
# Individual ops
# ---------------------------------------------------------------------------

def _require_target(rs: RequirementSet, action: EditAction) -> Optional[Requirement]:
    if not action.target_id:
        return None
    return rs.by_id(action.target_id)


def _op_update_field(rs, action, warnings):
    req = _require_target(rs, action)
    if not req:
        warnings.append(f"update_field: target {action.target_id} not found")
        return

    field = action.payload.get("field")
    value = action.payload.get("value")

    if field not in EDITABLE_FIELDS:
        warnings.append(f"update_field: field {field!r} not editable directly")
        return

    if field == "priority":
        try:
            value = Priority(value)
        except ValueError:
            warnings.append(f"update_field: invalid priority {value!r}")
            return
    elif field == "size":
        try:
            value = Size(value)
        except ValueError:
            warnings.append(f"update_field: invalid size {value!r}")
            return

    setattr(req, field, value)


def _op_add_requirement(rs, action, warnings):
    p = action.payload
    if "type" not in p or "title" not in p:
        warnings.append("add_requirement: type and title required")
        return
    try:
        item_type = ItemType(p["type"])
    except ValueError:
        warnings.append(f"add_requirement: invalid type {p.get('type')!r}")
        return

    new_req = Requirement(
        type=item_type,
        title=p["title"],
        description=p.get("description", ""),
        definition_of_done=p.get("definition_of_done"),
        parent_id=p.get("parent_id"),
        assignee=p.get("assignee"),
        priority=Priority(p.get("priority", "Medium")),
        size=Size(p.get("size", "?")),
    )
    rs.requirements.append(new_req)


def _op_delete(rs, action, warnings):
    req = _require_target(rs, action)
    if not req:
        warnings.append(f"delete: target {action.target_id} not found")
        return

    # Also remove children recursively, and drop any dependency refs pointing here.
    to_delete: set[str] = set()

    def collect(rid: str) -> None:
        to_delete.add(rid)
        for child in rs.children_of(rid):
            collect(child.id)

    collect(req.id)

    rs.requirements = [r for r in rs.requirements if r.id not in to_delete]
    for r in rs.requirements:
        r.dependency_ids = [d for d in r.dependency_ids if d not in to_delete]


def _op_reparent(rs, action, warnings):
    req = _require_target(rs, action)
    if not req:
        warnings.append(f"reparent: target {action.target_id} not found")
        return
    new_parent_id = action.payload.get("new_parent_id")
    if new_parent_id and not rs.by_id(new_parent_id):
        warnings.append(f"reparent: new parent {new_parent_id} not found")
        return
    req.parent_id = new_parent_id


def _op_dep(rs, action, warnings, *, add: bool):
    req = _require_target(rs, action)
    if not req:
        warnings.append(f"dependency: target {action.target_id} not found")
        return
    blocker = action.payload.get("blocked_by_id")
    if not blocker or not rs.by_id(blocker):
        warnings.append(f"dependency: blocker {blocker} not found")
        return
    if add and blocker not in req.dependency_ids:
        req.dependency_ids.append(blocker)
    elif not add and blocker in req.dependency_ids:
        req.dependency_ids.remove(blocker)


def _op_merge(rs, action, warnings):
    req = _require_target(rs, action)
    target = rs.by_id(action.payload.get("merge_into_id", ""))
    if not req or not target:
        warnings.append("merge: source or destination missing")
        return
    if req.type != target.type:
        warnings.append("merge: types must match")
        return

    # Reparent req's children to target, then delete req.
    for child in rs.children_of(req.id):
        child.parent_id = target.id
    # Merge descriptions.
    if req.description and req.description not in target.description:
        target.description = f"{target.description}\n\n{req.description}".strip()
    # Move dependency edges.
    for other in rs.requirements:
        other.dependency_ids = [
            target.id if d == req.id else d for d in other.dependency_ids
        ]
    rs.requirements = [r for r in rs.requirements if r.id != req.id]


def _op_split(rs, action, warnings):
    req = _require_target(rs, action)
    if not req:
        warnings.append(f"split: target {action.target_id} not found")
        return
    new_items = action.payload.get("new_items", [])
    if not new_items:
        warnings.append("split: no new_items provided")
        return
    for item in new_items:
        rs.requirements.append(
            Requirement(
                type=req.type,
                title=item.get("title", "Untitled"),
                description=item.get("description", ""),
                parent_id=req.parent_id,
                assignee=item.get("assignee", req.assignee),
                priority=Priority(item.get("priority", req.priority.value)),
                size=Size(item.get("size", req.size.value)),
            )
        )
    # Delete the original (and its children — split implies the children are reassigned manually after).
    _op_delete(rs, EditAction(op="delete_requirement", target_id=req.id), warnings)
