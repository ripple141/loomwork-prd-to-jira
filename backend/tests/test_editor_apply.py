"""
Smoke tests for the edit applier.

Doesn't require Anthropic or Jira credentials — pure logic tests.
Run with: python -m backend.tests.test_editor_apply
"""

from backend.classifier.editor_apply import apply_edit_plan
from backend.models import (
    EditAction,
    EditPlan,
    ItemType,
    Priority,
    Requirement,
    RequirementSet,
    Size,
)


def _sample_set() -> RequirementSet:
    epic = Requirement(type=ItemType.EPIC, title="Mobile checkout v2")
    story_a = Requirement(
        type=ItemType.STORY, title="Apple Pay integration", parent_id=epic.id,
        priority=Priority.HIGH,
    )
    story_b = Requirement(
        type=ItemType.STORY, title="Google Pay integration", parent_id=epic.id,
        priority=Priority.HIGH,
    )
    task = Requirement(
        type=ItemType.TASK, title="Add PassKit SDK", parent_id=story_a.id,
        size=Size.S,
    )
    return RequirementSet(
        requirements=[epic, story_a, story_b, task],
        prd_title="Test PRD",
    )


def test_update_field():
    rs = _sample_set()
    story_id = next(r.id for r in rs.requirements if r.title == "Apple Pay integration")
    plan = EditPlan(
        summary="Bump priority",
        actions=[EditAction(
            op="update_field",
            target_id=story_id,
            payload={"field": "priority", "value": "Highest"},
        )],
    )
    new_rs, warnings = apply_edit_plan(rs, plan)
    assert warnings == [], warnings
    updated = new_rs.by_id(story_id)
    assert updated.priority == Priority.HIGHEST
    print("[ok] update_field")


def test_delete_cascades_to_children():
    rs = _sample_set()
    story_id = next(r.id for r in rs.requirements if r.title == "Apple Pay integration")
    plan = EditPlan(
        summary="Delete story and its task",
        actions=[EditAction(op="delete_requirement", target_id=story_id)],
    )
    new_rs, warnings = apply_edit_plan(rs, plan)
    assert warnings == [], warnings
    assert new_rs.by_id(story_id) is None
    assert not any(r.title == "Add PassKit SDK" for r in new_rs.requirements), \
        "child task should have been deleted with parent"
    print("[ok] delete cascades")


def test_merge_stories_moves_children():
    rs = _sample_set()
    apple = next(r.id for r in rs.requirements if r.title == "Apple Pay integration")
    google = next(r.id for r in rs.requirements if r.title == "Google Pay integration")
    plan = EditPlan(
        summary="Merge Apple into Google",
        actions=[EditAction(
            op="merge", target_id=apple, payload={"merge_into_id": google},
        )],
    )
    new_rs, warnings = apply_edit_plan(rs, plan)
    assert warnings == [], warnings
    assert new_rs.by_id(apple) is None
    # Task formerly under apple should now be under google.
    task = next(r for r in new_rs.requirements if r.title == "Add PassKit SDK")
    assert task.parent_id == google
    print("[ok] merge moves children")


def test_reparent_validates_new_parent():
    rs = _sample_set()
    task = next(r.id for r in rs.requirements if r.title == "Add PassKit SDK")
    plan = EditPlan(
        summary="Reparent task to nonexistent epic",
        actions=[EditAction(
            op="reparent", target_id=task, payload={"new_parent_id": "does-not-exist"},
        )],
    )
    new_rs, warnings = apply_edit_plan(rs, plan)
    assert any("not found" in w for w in warnings), warnings
    # Task should still have its original parent.
    assert new_rs.by_id(task).parent_id is not None
    print("[ok] reparent validation")


def test_unknown_field_blocked():
    rs = _sample_set()
    epic_id = rs.epics()[0].id
    plan = EditPlan(
        summary="Try to update an unknown field",
        actions=[EditAction(
            op="update_field",
            target_id=epic_id,
            payload={"field": "id", "value": "hacked"},
        )],
    )
    new_rs, warnings = apply_edit_plan(rs, plan)
    assert any("not editable" in w for w in warnings)
    assert new_rs.by_id(epic_id).id == epic_id
    print("[ok] unknown field blocked")


if __name__ == "__main__":
    test_update_field()
    test_delete_cascades_to_children()
    test_merge_stories_moves_children()
    test_reparent_validates_new_parent()
    test_unknown_field_blocked()
    print("\nAll tests passed.")
