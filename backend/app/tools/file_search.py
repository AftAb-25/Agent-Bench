"""Full-text and regex search tool over extracted benchmark documents."""

import re
from typing import Any, Dict, List

from app.tools.base import BaseTool, ToolContext, ToolResult


class FileSearchTool(BaseTool):
    name = "file_search"
    description = (
        "Search extracted document text across all attached PDFs for keywords or regex patterns. "
        "Returns matching snippets with document ID, filename, and page number."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Keyword, phrase, or regex pattern to search for.",
            },
            "use_regex": {
                "type": "boolean",
                "description": "If true, treat query as a regular expression. Defaults to false.",
            },
            "max_matches": {
                "type": "integer",
                "description": "Maximum number of snippet matches to return (1-25). Defaults to 10.",
            },
        },
        "required": ["query"],
    }

    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        query = arguments.get("query")
        if not isinstance(query, str) or not query.strip():
            return ToolResult(success=False, error="Argument 'query' must be a non-empty string.")
        use_regex = bool(arguments.get("use_regex", False))
        max_matches = max(1, min(int(arguments.get("max_matches", 10)), 25))

        try:
            pattern = re.compile(query if use_regex else re.escape(query), re.IGNORECASE)
        except re.error as exc:
            return ToolResult(success=False, error=f"Invalid regular expression: {exc}")

        matches: List[Dict[str, Any]] = []
        for doc_id, pages in context.documents.items():
            meta = context.document_meta.get(doc_id, {})
            fname = meta.get("original_filename", meta.get("filename", doc_id))
            for page in pages:
                for match in pattern.finditer(page.text):
                    start = max(0, match.start() - 100)
                    end = min(len(page.text), match.end() + 140)
                    snippet = page.text[start:end].replace("\n", " ").strip()
                    matches.append(
                        {
                            "document_id": doc_id,
                            "filename": fname,
                            "page_number": page.page_number,
                            "matched_text": match.group(0),
                            "snippet": snippet,
                        }
                    )
                    if len(matches) >= max_matches:
                        break
                if len(matches) >= max_matches:
                    break
            if len(matches) >= max_matches:
                break

        return ToolResult(
            success=True,
            data={"query": query, "match_count": len(matches), "matches": matches},
        )
