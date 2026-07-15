"""
Research Paper MCP Server
Exposes 5 tools to Claude Desktop for conversational literature review.
"""

from mcp.server.fastmcp import FastMCP
import httpx
import xml.etree.ElementTree as ET
import pypdf
import io
import re
from typing import Optional

mcp = FastMCP("Research Paper Server")

ARXIV_API = "https://export.arxiv.org/api/query"
ARXIV_PDF_BASE = "https://arxiv.org/pdf/"


# ── Tool 1: arXiv Search ────────────────────────────────────────────────────

@mcp.tool()
async def search_arxiv(query: str, max_results: int = 5) -> str:
    """
    Search arXiv for research papers matching a query.

    Args:
        query: Search terms (e.g. 'retrieval augmented generation')
        max_results: Number of results to return (default 5, max 20)
    """
    max_results = min(max_results, 20)
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(ARXIV_API, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }

    entries = root.findall("atom:entry", ns)
    if not entries:
        return "No papers found for that query."

    results = []
    for entry in entries:
        title = entry.findtext("atom:title", namespaces=ns, default="").strip()
        summary = entry.findtext("atom:summary", namespaces=ns, default="").strip()
        published = entry.findtext("atom:published", namespaces=ns, default="")[:10]
        arxiv_id = entry.findtext("atom:id", namespaces=ns, default="").split("/abs/")[-1]
        authors = [
            a.findtext("atom:name", namespaces=ns, default="")
            for a in entry.findall("atom:author", ns)
        ]

        results.append(
            f"ID: {arxiv_id}\n"
            f"Title: {title}\n"
            f"Authors: {', '.join(authors[:3])}{'...' if len(authors) > 3 else ''}\n"
            f"Published: {published}\n"
            f"Abstract: {summary[:300]}...\n"
        )

    return "\n---\n".join(results)


# ── Tool 2: Fetch Paper Metadata ────────────────────────────────────────────

@mcp.tool()
async def fetch_paper(arxiv_id: str) -> str:
    """
    Fetch full metadata for a specific arXiv paper by ID.

    Args:
        arxiv_id: The arXiv paper ID (e.g. '2307.09288' or '2307.09288v1')
    """
    arxiv_id = arxiv_id.strip().split("v")[0]  # strip version if present
    params = {"id_list": arxiv_id, "max_results": 1}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(ARXIV_API, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }

    entry = root.find("atom:entry", ns)
    if entry is None:
        return f"No paper found with ID: {arxiv_id}"

    title = entry.findtext("atom:title", namespaces=ns, default="").strip()
    summary = entry.findtext("atom:summary", namespaces=ns, default="").strip()
    published = entry.findtext("atom:published", namespaces=ns, default="")[:10]
    updated = entry.findtext("atom:updated", namespaces=ns, default="")[:10]
    authors = [
        a.findtext("atom:name", namespaces=ns, default="")
        for a in entry.findall("atom:author", ns)
    ]
    categories = [
        c.get("term", "")
        for c in entry.findall("atom:category", ns)
    ]
    comment = entry.findtext("arxiv:comment", namespaces=ns, default="N/A")

    return (
        f"Title: {title}\n"
        f"arXiv ID: {arxiv_id}\n"
        f"Authors: {', '.join(authors)}\n"
        f"Published: {published} | Updated: {updated}\n"
        f"Categories: {', '.join(categories)}\n"
        f"Comment: {comment}\n\n"
        f"Abstract:\n{summary}\n\n"
        f"PDF URL: {ARXIV_PDF_BASE}{arxiv_id}"
    )


# ── Tool 3: PDF Text Extraction ─────────────────────────────────────────────

@mcp.tool()
async def extract_pdf_text(arxiv_id: str, max_pages: int = 8) -> str:
    """
    Download and extract text from the PDF of an arXiv paper.

    Args:
        arxiv_id: The arXiv paper ID (e.g. '2307.09288')
        max_pages: Maximum number of pages to extract (default 8)
    """
    pdf_url = f"{ARXIV_PDF_BASE}{arxiv_id}"

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        resp = await client.get(pdf_url)
        resp.raise_for_status()

    reader = pypdf.PdfReader(io.BytesIO(resp.content))
    total_pages = len(reader.pages)
    pages_to_read = min(max_pages, total_pages)

    text_chunks = []
    for i in range(pages_to_read):
        page_text = reader.pages[i].extract_text() or ""
        # Clean up whitespace artifacts common in PDF extraction
        page_text = re.sub(r"\s+", " ", page_text).strip()
        if page_text:
            text_chunks.append(f"[Page {i+1}]\n{page_text}")

    if not text_chunks:
        return "Could not extract text from this PDF."

    extracted = "\n\n".join(text_chunks)
    return (
        f"Extracted {pages_to_read} of {total_pages} pages from arXiv:{arxiv_id}\n\n"
        + extracted
    )


# ── Tool 4: Author Lookup ───────────────────────────────────────────────────

@mcp.tool()
async def lookup_author(author_name: str, max_results: int = 5) -> str:
    """
    Look up recent papers by a specific author on arXiv.

    Args:
        author_name: Full or partial author name (e.g. 'Yann LeCun')
        max_results: Number of papers to return (default 5)
    """
    max_results = min(max_results, 20)
    params = {
        "search_query": f"au:{author_name}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(ARXIV_API, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
    }

    entries = root.findall("atom:entry", ns)
    if not entries:
        return f"No papers found for author: {author_name}"

    results = []
    for entry in entries:
        title = entry.findtext("atom:title", namespaces=ns, default="").strip()
        published = entry.findtext("atom:published", namespaces=ns, default="")[:10]
        arxiv_id = entry.findtext("atom:id", namespaces=ns, default="").split("/abs/")[-1]
        co_authors = [
            a.findtext("atom:name", namespaces=ns, default="")
            for a in entry.findall("atom:author", ns)
        ]
        summary = entry.findtext("atom:summary", namespaces=ns, default="").strip()

        results.append(
            f"ID: {arxiv_id}\n"
            f"Title: {title}\n"
            f"Co-authors: {', '.join(co_authors[:4])}\n"
            f"Published: {published}\n"
            f"Abstract: {summary[:200]}...\n"
        )

    return f"Papers by '{author_name}':\n\n" + "\n---\n".join(results)


# ── Tool 5: Multi-Paper Comparison ──────────────────────────────────────────

@mcp.tool()
async def compare_papers(arxiv_ids: str) -> str:
    """
    Fetch and compare metadata for multiple arXiv papers side by side.

    Args:
        arxiv_ids: Comma-separated list of arXiv IDs (e.g. '2307.09288,2303.08774')
    """
    ids = [id.strip() for id in arxiv_ids.split(",") if id.strip()]
    if not ids:
        return "Please provide at least one arXiv ID."
    if len(ids) > 6:
        return "Please provide 6 or fewer paper IDs for comparison."

    params = {"id_list": ",".join(ids), "max_results": len(ids)}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(ARXIV_API, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }

    entries = root.findall("atom:entry", ns)
    if not entries:
        return "Could not fetch any of the provided paper IDs."

    rows = []
    for entry in entries:
        title = entry.findtext("atom:title", namespaces=ns, default="").strip()
        published = entry.findtext("atom:published", namespaces=ns, default="")[:10]
        arxiv_id = entry.findtext("atom:id", namespaces=ns, default="").split("/abs/")[-1]
        authors = [
            a.findtext("atom:name", namespaces=ns, default="")
            for a in entry.findall("atom:author", ns)
        ]
        categories = [
            c.get("term", "")
            for c in entry.findall("atom:category", ns)
        ]
        summary = entry.findtext("atom:summary", namespaces=ns, default="").strip()

        rows.append(
            f"── Paper: {arxiv_id} ──\n"
            f"Title     : {title}\n"
            f"Authors   : {', '.join(authors[:3])}{'...' if len(authors) > 3 else ''}\n"
            f"Published : {published}\n"
            f"Categories: {', '.join(categories[:3])}\n"
            f"Abstract  : {summary[:250]}...\n"
        )

    header = f"Comparison of {len(rows)} papers\n{'='*50}\n"
    return header + "\n\n".join(rows)


# ── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
