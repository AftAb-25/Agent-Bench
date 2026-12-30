"""Generates realistic sample financial PDFs matching predefined task ground truth."""

import io
from typing import List, Tuple

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def _build_pdf_from_pages(pages_lines: List[List[str]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for lines in pages_lines:
        y = 750
        for line in lines:
            c.drawString(50, y, line)
            y -= 18
        c.showPage()
    c.save()
    return buf.getvalue()


def generate_sample_financial_pdfs() -> List[Tuple[str, bytes]]:
    """Return two realistic multi-page financial PDFs (FY2024 Annual & FY2023 Comparative)."""
    fy2024_pdf = _build_pdf_from_pages(
        [
            [
                "ACME CLOUD SYSTEMS INC. - FY2024 ANNUAL FINANCIAL REPORT",
                "Reporting Period: FY2024 (Fiscal Year Ended December 31, 2024)",
                "All monetary figures are reported in USD millions unless otherwise noted.",
                "",
                "Consolidated Statement of Operations (FY2024):",
                "Total Revenue: $1,245.6 million (up 14.8% YoY from $1,085.0 million in FY2023)",
                "Cost of Revenue: $716.2 million",
                "Gross Profit: $529.4 million (Gross Profit Margin: 42.5%)",
                "Total Operating and Non-Operating Expenses: $982.4 million",
                "Net Income: $263.2 million (Net Profit Margin: 21.13%)",
            ],
            [
                "ACME CLOUD SYSTEMS INC. - CONSOLIDATED BALANCE SHEET (FY2024)",
                "As of December 31, 2024 (in USD millions):",
                "Current Assets: $860.0 million (Cash & Equivalents: $510.0M, Receivables: $350.0M)",
                "Non-Current Assets: $2,560.0 million",
                "Total Assets: $3,420.0 million",
                "Current Liabilities: $400.0 million",
                "Long-Term Debt and Other Liabilities: $1,450.0 million",
                "Total Liabilities: $1,850.0 million",
                "Total Debt: $1,850.0 million",
                "Shareholders Equity: $1,570.0 million",
            ],
            [
                "ACME CLOUD SYSTEMS INC. - RISK FACTORS & LIQUIDITY OUTLOOK (FY2024)",
                "Liquidity Posture: Strong liquidity with current ratio of 2.15 and $510M cash reserve.",
                "Key Operational Risks:",
                "1. Cloud infrastructure compute cost volatility could compress gross margin.",
                "2. Enterprise renewal cycles in EMEA slowed by 12 days in Q4 FY2024.",
                "3. Foreign exchange exposure across EUR and GBP accounts for 28% of revenue.",
                "Strategic Outlook: Expanding AI observability suite and enterprise multi-year contracts.",
            ],
        ]
    )

    fy2023_pdf = _build_pdf_from_pages(
        [
            [
                "ACME CLOUD SYSTEMS INC. - FY2023 ANNUAL FINANCIAL REPORT",
                "Reporting Period: FY2023 (Fiscal Year Ended December 31, 2023)",
                "All monetary figures in USD millions.",
                "",
                "Consolidated Statement of Operations (FY2023):",
                "Total Revenue: $1,085.0 million",
                "Total Operating and Non-Operating Expenses: $870.0 million",
                "Net Income: $215.0 million",
                "Total Assets: $3,010.0 million",
                "Total Liabilities: $1,690.0 million",
            ],
            [
                "ACME CLOUD SYSTEMS INC. - FY2023 NOTES & RECONCILIATION",
                "Note: Preliminary Q4 FY2023 press release initially cited revenue of $1,082.0 million",
                "prior to a $3.0 million deferred revenue audit adjustment reflected in the final FY2023 filing.",
            ],
        ]
    )

    return [
        ("acme_fy2024_financial_report.pdf", fy2024_pdf),
        ("acme_fy2023_financial_report.pdf", fy2023_pdf),
    ]
