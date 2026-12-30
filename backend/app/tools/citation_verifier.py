"""Citation verification tool checking claims against extracted document page text."""

import re
from typing import Any, Dict, List

from app.tools.base import BaseTool, ToolContext, ToolResult


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def verify_single_citation(
    citation: Dict[str, Any], context: ToolContext
) -> Dict[str, Any]:
    doc_ref = str(citation.get("document_id") or citation.get("filename") or "").strip()
    page_num = citation.get("page_number") or citation.get("page")
    quote = str(citation.get("quote") or citation.get("evidence") or citation.get("value") or "").strip()

    if page_num is None:
        return {
            "citation": citation,
            "verified": False,
            "reason": "Missing page_number in citation.",
        }

    try:
        page_num_int = int(page_num)
    except (TypeError, ValueError):
        return {
            "citation": citation,
            "verified": False,
            "reason": f"Invalid page_number '{page_num}'.",
        }

    target_pages = []
    for doc_id, pages in context.documents.items():
        meta = context.document_meta.get(doc_id, {})
        fname = meta.get("original_filename", meta.get("filename", doc_id))
        if not doc_ref or doc_ref.lower() in (doc_id.lower(), fname.lower()):
            for p in pages:
                if p.page_number == page_num_int:
                    target_pages.append((doc_id, fname, p))

    if not target_pages:
        return {
            "citation": citation,
            "verified": False,
            "reason": f"Document '{doc_ref or 'any'}' page {page_num_int} does not exist.",
        }

    if not quote:
        return {
            "citation": citation,
            "verified": False,
            "reason": "Citation has no quote or value to verify against page text.",
        }

    norm_quote = _normalize(quote)
    # Also allow numeric-only match (e.g. "$1,245.6" vs "1245.6")
    numeric_tokens = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", quote)
    clean_numbers = [n.replace(",", "") for n in numeric_tokens]

    for doc_id, fname, page in target_pages:
        norm_page = _normalize(page.text)
        if norm_quote in norm_page:
            return {
                "citation": citation,
                "verified": True,
                "matched_document": fname,
                "matched_page": page.page_number,
                "reason": "Exact text match found on cited page.",
            }
        # Token overlap check for paraphrased or slightly reformatted excerpts
        words = [w for w in re.findall(r"[a-z0-9.]+", norm_quote) if len(w) > 2]
        if words:
            hits = sum(1 for w in words if w in norm_page)
            if hits / len(words) >= 0.75:
                return {
                    "citation": citation,
                    "verified": True,
                    "matched_document": fname,
                    "matched_page": page.page_number,
                    "reason": "High-confidence token match on cited page.",
                }
        if clean_numbers:
            page_nums = [n.replace(",", "") for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", page.text)]
            if all(num in page_nums for num in clean_numbers):
                return {
                    "citation": citation,
                    "verified": True,
                    "matched_document": fname,
                    "matched_page": page.page_number,
                    "reason": "Numeric value verified on cited page.",
                }

    return {
        "citation": citation,
        "verified": False,
        "reason": f"Cited text/value '{quote[:80]}' was not found on page {page_num_int}.",
    }


class CitationVerifierTool(BaseTool):
    name = "citation_verifier"
    description = (
        "Verify that a list of page-level citations accurately match text or numbers in the uploaded PDFs. "
        "Returns per-citation verification results and flags unsupported citations."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "document_id": {"type": "string"},
                        "filename": {"type": "string"},
                        "page_number": {"type": "integer"},
                        "quote": {"type": "string"},
                    },
                    "required": ["page_number", "quote"],
                },
                "description": "List of citations to verify.",
            }
        },
        "required": ["citations"],
    }

    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        citations = arguments.get("citations")
        if not isinstance(citations, list) or not citations:
            return ToolResult(
                success=False,
                error="Argument 'citations' must be a non-empty list of citation objects.",
            )

        results: List[Dict[str, Any]] = [
            verify_single_citation(c, context) if isinstance(c, dict) else {"verified": False, "reason": "Invalid citation object."}
            for c in citations
        ]
        verified_count = sum(1 for r in results if r["verified"])
        return ToolResult(
            success=True,
            data={
                "total": len(results),
                "verified_count": verified_count,
                "unverified_count": len(results) - verified_count,
                "verification_rate": round(verified_count / len(results), 4),
                "results": results,
            },
        )
