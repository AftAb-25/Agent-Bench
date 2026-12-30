"""Unit tests for all 5 sandboxed agent tools and ToolRegistry."""

import io
import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.services.sample_data import generate_sample_financial_pdfs
from app.tools.base import DocumentPageData, ToolContext
from app.tools.citation_verifier import CitationVerifierTool
from app.tools.file_search import FileSearchTool
from app.tools.pdf_extractor import PDFExtractorTool, extract_pdf_pages
from app.tools.python_calculator import PythonCalculatorTool, SafeMathError, evaluate_math_script
from app.tools.registry import ToolRegistry
from app.tools.structured_output import StructuredOutputTool


def _make_blank_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.showPage()
    c.save()
    return buf.getvalue()


def _sample_context() -> ToolContext:
    return ToolContext(
        documents={
            "doc-1": [
                DocumentPageData(
                    document_id="doc-1",
                    filename="acme_fy2024.pdf",
                    page_number=1,
                    text="Total Revenue: $1,245.6 million. Net Income: $263.2 million. Reporting Period: FY2024.",
                ),
                DocumentPageData(
                    document_id="doc-1",
                    filename="acme_fy2024.pdf",
                    page_number=2,
                    text="Current Assets: $860.0 million. Current Liabilities: $400.0 million. Total Assets: $3,420.0 million.",
                ),
            ]
        },
        document_meta={
            "doc-1": {
                "filename": "acme_fy2024.pdf",
                "original_filename": "acme_fy2024.pdf",
                "page_count": 2,
                "is_scanned": False,
                "ocr_warning": None,
            }
        },
        expected_schema={"required_keys": ["revenue", "citations"], "output_format": "json"},
    )


def test_pdf_extraction_and_scanned_detection():
    samples = generate_sample_financial_pdfs()
    _, fy2024_bytes = samples[0]
    extracted = extract_pdf_pages(fy2024_bytes)
    assert extracted.page_count == 3
    assert extracted.is_scanned is False
    assert "1,245.6" in extracted.pages[0].raw_text
    assert "3,420.0" in extracted.pages[1].raw_text

    blank = extract_pdf_pages(_make_blank_pdf())
    assert blank.page_count == 1
    assert blank.is_scanned is True
    assert blank.ocr_warning is not None and "OCR" in blank.ocr_warning


@pytest.mark.asyncio
async def test_python_calculator_ratios_and_sandbox_security():
    tool = PythonCalculatorTool()
    ctx = _sample_context()

    res = await tool.execute(
        {
            "expression": (
                "current_ratio = 860.0 / 400.0\n"
                "gross_margin = 529.4 / 1245.6\n"
                "net_margin = 263.2 / 1245.6"
            )
        },
        ctx,
    )
    assert res.success is True
    assert res.data["variables"]["current_ratio"] == pytest.approx(2.15, rel=1e-3)
    assert res.data["variables"]["net_margin"] == pytest.approx(0.2113, rel=1e-2)

    # Security: block imports, eval, attribute traversal, huge exponents
    for unsafe in [
        "__import__('os').system('echo hacked')",
        "eval('1+1')",
        "open('/etc/passwd')",
        "2 ** 10000",
        "x = ().__class__.__base__",
    ]:
        blocked = await tool.execute({"expression": unsafe}, ctx)
        assert blocked.success is False

    # Division by zero handled gracefully
    div_zero = await tool.execute({"expression": "10 / 0"}, ctx)
    assert div_zero.success is False
    assert "Division by zero" in div_zero.error


@pytest.mark.asyncio
async def test_file_search_and_citation_verifier():
    ctx = _sample_context()
    search = FileSearchTool()
    res = await search.execute({"query": "1,245.6"}, ctx)
    assert res.success is True
    assert res.data["match_count"] == 1
    assert res.data["matches"][0]["page_number"] == 1

    verifier = CitationVerifierTool()
    v_res = await verifier.execute(
        {
            "citations": [
                {"filename": "acme_fy2024.pdf", "page_number": 1, "quote": "Total Revenue: $1,245.6 million"},
                {"filename": "acme_fy2024.pdf", "page_number": 2, "quote": "Fabricated value $99,999 million"},
            ]
        },
        ctx,
    )
    assert v_res.success is True
    assert v_res.data["verified_count"] == 1
    assert v_res.data["unverified_count"] == 1
    assert v_res.data["results"][0]["verified"] is True
    assert v_res.data["results"][1]["verified"] is False


@pytest.mark.asyncio
async def test_structured_output_and_registry_allowlist():
    ctx = _sample_context()
    out_tool = StructuredOutputTool()

    table_res = await out_tool.execute(
        {
            "output_format": "markdown_table",
            "data": {"revenue": 1245.6, "citations": [{"page_number": 1, "quote": "1245.6"}]},
            "table_headers": ["Metric", "FY2024"],
            "table_rows": [["Revenue", "$1,245.6M"]],
        },
        ctx,
    )
    assert table_res.success is True
    assert table_res.data["schema_valid"] is True
    assert "| Metric | FY2024 |" in table_res.data["rendered_output"]

    registry = ToolRegistry()
    unknown = await registry.execute("shell_exec", {"cmd": "whoami"}, ctx)
    assert unknown.success is False
    assert "Unknown or disallowed tool" in unknown.error
