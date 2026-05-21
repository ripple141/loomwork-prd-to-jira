"""
PRD ingestion.

Two paths:
1. File upload — .md, .txt, .docx, .pdf. Returns plain text.
2. Confluence URL — fetches page content via the Confluence Cloud REST API.

Both return a (title, text) tuple plus a source string for provenance.
"""

from __future__ import annotations

import io
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)


@dataclass
class IngestedPRD:
    title: str
    text: str
    source: str  # "upload:filename" or "confluence:page_id"


# ---------------------------------------------------------------------------
# File upload
# ---------------------------------------------------------------------------

def ingest_file(filename: str, content: bytes) -> IngestedPRD:
    """Detect file type from extension and extract text."""
    ext = os.path.splitext(filename)[1].lower()
    if ext in (".md", ".markdown", ".txt"):
        text = content.decode("utf-8", errors="replace")
    elif ext == ".docx":
        text = _extract_docx(content)
    elif ext == ".pdf":
        text = _extract_pdf(content)
    else:
        raise ValueError(
            f"Unsupported file type: {ext}. Use .md, .txt, .docx, or .pdf."
        )

    title = _guess_title(text, filename)
    return IngestedPRD(title=title, text=text, source=f"upload:{filename}")


def _extract_docx(content: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(content))
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    # Tables, too — PRDs often have requirements in tables.
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            if row_text.strip(" |"):
                parts.append(row_text)
    return "\n".join(parts)


def _extract_pdf(content: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(content))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _guess_title(text: str, fallback: str) -> str:
    # Look for the first markdown H1 or non-empty line.
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^#\s+(.+)$", stripped)
        if m:
            return m.group(1).strip()
        # First substantive line — cap length.
        return stripped[:100]
    return os.path.splitext(fallback)[0]


# ---------------------------------------------------------------------------
# Confluence
# ---------------------------------------------------------------------------

def ingest_confluence_url(
    url: str,
    *,
    base_url: Optional[str] = None,
    email: Optional[str] = None,
    api_token: Optional[str] = None,
) -> IngestedPRD:
    """
    Fetch a Confluence page by URL and extract its text.

    Credentials default to env vars CONFLUENCE_BASE_URL / CONFLUENCE_EMAIL /
    CONFLUENCE_API_TOKEN. The base_url should be like 'https://yourorg.atlassian.net'.
    """
    base_url = (base_url or os.getenv("CONFLUENCE_BASE_URL", "")).rstrip("/")
    email = email or os.getenv("CONFLUENCE_EMAIL")
    api_token = api_token or os.getenv("CONFLUENCE_API_TOKEN")

    if not (base_url and email and api_token):
        raise RuntimeError(
            "Confluence credentials missing. Set CONFLUENCE_BASE_URL, "
            "CONFLUENCE_EMAIL, and CONFLUENCE_API_TOKEN."
        )

    page_id = _extract_confluence_page_id(url)
    if not page_id:
        raise ValueError(
            f"Could not extract page ID from URL: {url}. "
            "Expected a URL like '.../pages/123456789/Title' or '.../viewpage.action?pageId=...'."
        )

    # v2 API: GET /wiki/api/v2/pages/{id}?body-format=storage
    api_url = f"{base_url}/wiki/api/v2/pages/{page_id}"
    log.info("Fetching Confluence page %s", api_url)

    with httpx.Client(auth=(email, api_token), timeout=30.0) as client:
        resp = client.get(api_url, params={"body-format": "storage"})
        resp.raise_for_status()
        data = resp.json()

    title = data.get("title", f"Confluence page {page_id}")
    body_html = (data.get("body", {}) or {}).get("storage", {}).get("value", "")
    text = _html_to_text(body_html)
    return IngestedPRD(title=title, text=text, source=f"confluence:{page_id}")


def _extract_confluence_page_id(url: str) -> Optional[str]:
    parsed = urlparse(url)
    # Pattern 1: /wiki/spaces/SPACE/pages/123456789/Title
    m = re.search(r"/pages/(\d+)", parsed.path)
    if m:
        return m.group(1)
    # Pattern 2: ?pageId=123456789
    m = re.search(r"pageId=(\d+)", parsed.query)
    if m:
        return m.group(1)
    # Pattern 3: raw page id passed in
    if url.isdigit():
        return url
    return None


def _html_to_text(html: str) -> str:
    """Cheap HTML -> text conversion using BeautifulSoup. Good enough for PRDs."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    # Convert headings/list items to lines.
    for br in soup.find_all("br"):
        br.replace_with("\n")
    text = soup.get_text(separator="\n")
    # Collapse runs of blank lines.
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text
