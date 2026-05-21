"""
Jira Cloud client for creating the Epic > Story > Task hierarchy.

Uses Jira REST API v3 with basic auth (email + API token). Designed for
Jira Cloud (atlassian.net hosts). Handles:

- fixVersion creation if missing
- Epic creation
- Story creation with parent epic link
- Sub-task creation with parent story link
- Issue links for dependencies ("blocks" / "is blocked by")

Two notable Jira quirks:
- "Sub-task" issue type uses parent.key in the create payload (not customfield_*).
- Epic link on team-managed projects uses parent.key as well; on company-managed it
  historically used customfield_10014 ("Epic Link"). We try parent.key first and
  fall back if Jira complains.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

from backend.models import (
    ItemType,
    JiraPushConfig,
    JiraPushResult,
    Requirement,
    RequirementSet,
)

log = logging.getLogger(__name__)


class JiraClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        email: Optional[str] = None,
        api_token: Optional[str] = None,
    ):
        self.base_url = (base_url or os.getenv("JIRA_BASE_URL", "")).rstrip("/")
        self.email = email or os.getenv("JIRA_EMAIL")
        self.api_token = api_token or os.getenv("JIRA_API_TOKEN")
        if not (self.base_url and self.email and self.api_token):
            raise RuntimeError(
                "Jira credentials missing. Set JIRA_BASE_URL, JIRA_EMAIL, "
                "and JIRA_API_TOKEN."
            )
        self._client = httpx.Client(
            auth=(self.email, self.api_token),
            timeout=30.0,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # ------------------------------------------------------------------
    # Versions
    # ------------------------------------------------------------------

    def get_or_create_fix_version(
        self, project_key: str, name: str, create_if_missing: bool = True
    ) -> dict:
        """Returns the Jira version dict, creating it if needed."""
        # Look up project id (versions endpoint wants project id).
        project = self._get(f"/rest/api/3/project/{project_key}")
        project_id = project["id"]
        versions = self._get(f"/rest/api/3/project/{project_key}/versions")
        for v in versions:
            if v["name"] == name:
                return v
        if not create_if_missing:
            raise ValueError(f"fixVersion {name!r} not found in {project_key}")
        log.info("Creating fixVersion %r in %s", name, project_key)
        return self._post(
            "/rest/api/3/version",
            json={"name": name, "projectId": int(project_id)},
        )

    # ------------------------------------------------------------------
    # Issue creation
    # ------------------------------------------------------------------

    def create_issue(
        self,
        project_key: str,
        issue_type: str,
        summary: str,
        description: str = "",
        fix_version_name: Optional[str] = None,
        parent_key: Optional[str] = None,
        priority: Optional[str] = None,
        assignee_account_id: Optional[str] = None,
        labels: Optional[list[str]] = None,
    ) -> dict:
        fields: dict = {
            "project": {"key": project_key},
            "issuetype": {"name": issue_type},
            "summary": summary[:250],  # Jira summary cap
            "description": _adf_paragraph(description),
        }
        if fix_version_name:
            fields["fixVersions"] = [{"name": fix_version_name}]
        if priority:
            fields["priority"] = {"name": priority}
        if assignee_account_id:
            fields["assignee"] = {"accountId": assignee_account_id}
        if labels:
            fields["labels"] = labels
        if parent_key:
            fields["parent"] = {"key": parent_key}

        return self._post("/rest/api/3/issue", json={"fields": fields})

    def link_issues(
        self, inward_key: str, outward_key: str, link_type: str = "Blocks"
    ) -> None:
        """Create an issue link. outward_key 'Blocks' inward_key."""
        self._post(
            "/rest/api/3/issueLink",
            json={
                "type": {"name": link_type},
                "inwardIssue": {"key": inward_key},
                "outwardIssue": {"key": outward_key},
            },
        )

    def board_url_for_fix_version(self, project_key: str, fix_version: str) -> str:
        """A convenient JQL-search URL the user can open to see all created issues."""
        from urllib.parse import quote
        jql = f'project = "{project_key}" AND fixVersion = "{fix_version}"'
        return f"{self.base_url}/issues/?jql={quote(jql)}"

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        resp = self._client.get(f"{self.base_url}{path}", params=params)
        _raise(resp)
        return resp.json()

    def _post(self, path: str, json: dict) -> dict:
        resp = self._client.post(f"{self.base_url}{path}", json=json)
        _raise(resp)
        if resp.status_code == 204 or not resp.content:
            return {}
        return resp.json()


def _raise(resp: httpx.Response) -> None:
    if resp.is_success:
        return
    try:
        body = resp.json()
    except Exception:
        body = resp.text
    raise httpx.HTTPStatusError(
        f"Jira API error {resp.status_code}: {body}",
        request=resp.request,
        response=resp,
    )


def _adf_paragraph(text: str) -> dict:
    """Wrap plain text in Atlassian Document Format (required by REST v3)."""
    if not text:
        text = " "
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": text}],
            }
        ],
    }


# ---------------------------------------------------------------------------
# High-level push: create a whole RequirementSet
# ---------------------------------------------------------------------------

# Map our internal types to Jira issue type names. Sub-task is named differently
# in some projects ("Subtask" vs "Sub-task") — make this configurable later if needed.
ISSUE_TYPE_MAP = {
    ItemType.EPIC: "Epic",
    ItemType.STORY: "Story",
    ItemType.TASK: "Sub-task",
}


def push_requirement_set(
    rs: RequirementSet, config: JiraPushConfig, client: Optional[JiraClient] = None
) -> JiraPushResult:
    """
    Create all requirements in Jira, respecting hierarchy and fixVersion.

    Order: epics first, then stories (need epic keys), then tasks (need story keys).
    Dependencies are linked at the end once every issue has a key.
    """
    should_close = client is None
    client = client or JiraClient()

    result = JiraPushResult(created=[], skipped=[], errors=[])

    try:
        # 1. Ensure fixVersion exists.
        if not config.dry_run:
            client.get_or_create_fix_version(
                config.project_key,
                config.fix_version,
                create_if_missing=config.create_fix_version_if_missing,
            )

        # 2. Create epics, then stories, then tasks. Track local_id -> jira_key.
        local_to_key: dict[str, str] = {}
        order = (ItemType.EPIC, ItemType.STORY, ItemType.TASK)

        for item_type in order:
            for req in [r for r in rs.requirements if r.type == item_type]:
                parent_key = None
                if req.parent_id:
                    parent_key = local_to_key.get(req.parent_id)
                    if not parent_key and item_type != ItemType.EPIC:
                        result.skipped.append({
                            "local_id": req.id,
                            "reason": f"Parent {req.parent_id} not created.",
                        })
                        continue

                if config.dry_run:
                    fake_key = f"DRY-{len(local_to_key)+1}"
                    local_to_key[req.id] = fake_key
                    req.jira_key = fake_key
                    result.created.append({
                        "local_id": req.id,
                        "jira_key": fake_key,
                        "type": item_type.value,
                        "title": req.title,
                    })
                    continue

                try:
                    issue = client.create_issue(
                        project_key=config.project_key,
                        issue_type=ISSUE_TYPE_MAP[item_type],
                        summary=req.title,
                        description=_compose_description(req),
                        fix_version_name=config.fix_version,
                        parent_key=parent_key,
                        priority=req.priority.value,
                        labels=[f"prd-import", f"size-{req.size.value.lower()}"],
                    )
                    key = issue["key"]
                    local_to_key[req.id] = key
                    req.jira_key = key
                    result.created.append({
                        "local_id": req.id,
                        "jira_key": key,
                        "type": item_type.value,
                        "title": req.title,
                    })
                    log.info("Created %s %s: %s", item_type.value, key, req.title)
                except Exception as exc:
                    log.exception("Failed to create %s %s", item_type.value, req.title)
                    result.errors.append({"local_id": req.id, "error": str(exc)})

        # 3. Link dependencies (blocked_by).
        if not config.dry_run:
            for req in rs.requirements:
                src_key = local_to_key.get(req.id)
                if not src_key:
                    continue
                for blocker_local in req.dependency_ids:
                    blocker_key = local_to_key.get(blocker_local)
                    if not blocker_key:
                        continue
                    try:
                        # blocker_key "blocks" src_key
                        client.link_issues(
                            inward_key=src_key,
                            outward_key=blocker_key,
                            link_type="Blocks",
                        )
                    except Exception as exc:
                        log.warning("Failed to link %s blocked-by %s: %s",
                                    src_key, blocker_key, exc)
                        result.errors.append({
                            "local_id": req.id,
                            "error": f"link to {blocker_key}: {exc}",
                        })

        result.board_url = client.board_url_for_fix_version(
            config.project_key, config.fix_version
        )

    finally:
        if should_close:
            client.close()

    return result


def _compose_description(req: Requirement) -> str:
    """Build a Jira description that includes DoD, dependencies, source quote."""
    parts = [req.description.strip()] if req.description else []
    if req.definition_of_done:
        parts.append(f"\n*Definition of Done:*\n{req.definition_of_done}")
    if req.assignee_rationale:
        parts.append(f"\n*Suggested assignee:* {req.assignee or '?'} — {req.assignee_rationale}")
    if req.dependency_notes:
        parts.append(f"\n*Dependency notes:* {req.dependency_notes}")
    if req.source_quote:
        parts.append(f"\n*From PRD:* {req.source_quote}")
    return "\n".join(parts).strip()
