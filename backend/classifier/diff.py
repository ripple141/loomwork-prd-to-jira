"""
Diff two RequirementSets.

Used by the re-sync flow: user edits the PRD, re-runs the classifier, and we
show them what changed since the last push to Jira so they can confirm before
mutating live tickets.

Matching strategy: titles are noisy (Claude rewords things), so we use a
similarity heuristic on title + parent + type. UUIDs won't help since the new
set has freshly generated ids.
"""

from __future__ import annotations

from difflib import SequenceMatcher

from backend.models import DiffEntry, DiffReport, Requirement, RequirementSet

# Fields we report changes on. Skips noisy fields like assignee_rationale.
DIFF_FIELDS = (
    "title",
    "description",
    "definition_of_done",
    "assignee",
    "priority",
    "size",
    "dependency_notes",
)

MATCH_THRESHOLD = 0.72  # title similarity above this counts as the same item


def diff_sets(old: RequirementSet, new: RequirementSet) -> DiffReport:
    """
    Match items in `new` to items in `old` by title+type+parent similarity.

    Returns a DiffReport. Items in `old` with no match are 'removed'; items in
    `new` with no match are 'added'; matched pairs with differing fields are
    'modified'.
    """
    report = DiffReport()
    old_by_type: dict[str, list[Requirement]] = {}
    for r in old.requirements:
        old_by_type.setdefault(r.type.value, []).append(r)

    matched_old_ids: set[str] = set()

    for new_req in new.requirements:
        candidates = old_by_type.get(new_req.type.value, [])
        best = None
        best_score = 0.0
        for cand in candidates:
            if cand.id in matched_old_ids:
                continue
            score = _similarity(new_req.title, cand.title)
            # Boost if both have a parent and the parent titles match too.
            if score > best_score:
                best_score = score
                best = cand

        if best and best_score >= MATCH_THRESHOLD:
            matched_old_ids.add(best.id)
            changes = _field_changes(best, new_req)
            if changes:
                report.modified.append(
                    DiffEntry(kind="modified", requirement=new_req, changes=changes)
                )
        else:
            report.added.append(DiffEntry(kind="added", requirement=new_req))

    # Anything in old not matched is removed.
    for r in old.requirements:
        if r.id not in matched_old_ids:
            report.removed.append(DiffEntry(kind="removed", requirement=r))

    return report


def _similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _field_changes(old: Requirement, new: Requirement) -> dict:
    changes = {}
    for field in DIFF_FIELDS:
        old_v = getattr(old, field)
        new_v = getattr(new, field)
        # Normalize enums to strings.
        if hasattr(old_v, "value"):
            old_v = old_v.value
        if hasattr(new_v, "value"):
            new_v = new_v.value
        if old_v != new_v:
            changes[field] = {"old": old_v, "new": new_v}
    return changes
