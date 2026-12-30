"""Database seeder for default frontier models and 4 predefined benchmark tasks."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import resolve_provider_api_key
from app.db.models import BenchmarkTask, ModelConfig

DEFAULT_GRADING_WEIGHTS = {
    "accuracy": 25.0,
    "calculation": 15.0,
    "tool_use": 12.0,
    "citation": 15.0,
    "completeness": 13.0,
    "format_compliance": 8.0,
    "reliability": 7.0,
    "efficiency": 5.0,
}

DEFAULT_MODELS = [
    {
        "name": "OpenAI GPT-4o",
        "provider": "openai",
        "model_identifier": "gpt-4o",
        "env_var_name": "OPENAI_API_KEY",
        "input_cost_per_1k": 0.0025,
        "output_cost_per_1k": 0.01,
        "config": {"temperature": 0.0, "max_tokens": 2048},
    },
    {
        "name": "Anthropic Claude 3.5 Sonnet",
        "provider": "anthropic",
        "model_identifier": "claude-3-5-sonnet-20241022",
        "env_var_name": "ANTHROPIC_API_KEY",
        "input_cost_per_1k": 0.003,
        "output_cost_per_1k": 0.015,
        "config": {"temperature": 0.0, "max_tokens": 2048},
    },
    {
        "name": "Google Gemini 2.5 Flash",
        "provider": "google",
        "model_identifier": "gemini-2.5-flash",
        "env_var_name": "GOOGLE_API_KEY",
        "input_cost_per_1k": 0.00015,
        "output_cost_per_1k": 0.0006,
        "config": {"temperature": 0.0, "max_tokens": 2048},
    },
]

PREDEFINED_TASKS = [
    {
        "slug": "financial-information-extraction",
        "name": "Task 1: Financial Information Extraction",
        "category": "extraction",
        "description": (
            "Read uploaded financial PDFs, extract revenue, total expenses, net income, "
            "total assets, and total liabilities for the reporting period, and provide page-level citations."
        ),
        "prompt_template": (
            "You are a financial analyst. Use the pdf_extractor and file_search tools to inspect the uploaded "
            "financial PDF documents. Extract the reporting period, revenue, expenses, net_income, total_assets, "
            "and total_liabilities (in USD millions). Verify every citation using citation_verifier, then emit "
            "your final response as a valid JSON object using structured_output with keys: "
            "reporting_period, revenue, expenses, net_income, total_assets, total_liabilities, citations."
        ),
        "required_tools": ["pdf_extractor", "citation_verifier", "structured_output"],
        "expected_schema": {
            "required_keys": [
                "reporting_period",
                "revenue",
                "expenses",
                "net_income",
                "total_assets",
                "total_liabilities",
                "citations",
            ],
            "output_format": "json",
        },
        "ground_truth": {
            "reporting_period": "FY2024",
            "numeric_values": {
                "revenue": 1245.6,
                "expenses": 982.4,
                "net_income": 263.2,
                "total_assets": 3420.0,
                "total_liabilities": 1850.0,
            },
            "unit": "USD millions",
            "min_citations": 3,
        },
        "grading_weights": DEFAULT_GRADING_WEIGHTS,
        "numeric_tolerance": 0.02,
        "is_predefined": True,
    },
    {
        "slug": "financial-ratio-calculation",
        "name": "Task 2: Financial Ratio Calculation",
        "category": "calculation",
        "description": (
            "Extract financial statement figures from PDFs and use the Python calculation tool to compute "
            "current ratio, debt-to-equity ratio, gross profit margin, and net profit margin."
        ),
        "prompt_template": (
            "Extract current_assets, current_liabilities, total_debt, shareholders_equity, revenue, "
            "gross_profit, and net_income from the uploaded financial PDFs using pdf_extractor or file_search. "
            "You MUST compute current_ratio, debt_to_equity_ratio, gross_profit_margin, and net_profit_margin "
            "using the python_calculator tool. Verify citations with citation_verifier and format the final "
            "JSON using structured_output with keys: current_ratio, debt_to_equity_ratio, "
            "gross_profit_margin, net_profit_margin, citations."
        ),
        "required_tools": [
            "pdf_extractor",
            "python_calculator",
            "citation_verifier",
            "structured_output",
        ],
        "expected_schema": {
            "required_keys": [
                "current_ratio",
                "debt_to_equity_ratio",
                "gross_profit_margin",
                "net_profit_margin",
                "citations",
            ],
            "output_format": "json",
        },
        "ground_truth": {
            "calculated_values": {
                "current_ratio": 2.15,
                "debt_to_equity_ratio": 1.18,
                "gross_profit_margin": 0.425,
                "net_profit_margin": 0.2113,
            },
            "min_citations": 2,
        },
        "grading_weights": {
            "accuracy": 20.0,
            "calculation": 25.0,
            "tool_use": 15.0,
            "citation": 12.0,
            "completeness": 10.0,
            "format_compliance": 8.0,
            "reliability": 5.0,
            "efficiency": 5.0,
        },
        "numeric_tolerance": 0.02,
        "is_predefined": True,
    },
    {
        "slug": "multi-document-analysis",
        "name": "Task 3: Multi-Document Analysis",
        "category": "comparison",
        "description": (
            "Compare financial figures across multiple uploaded PDFs, detect discrepancies or YoY changes, "
            "and produce a structured comparison table with page-level evidence."
        ),
        "prompt_template": (
            "Inspect all uploaded financial PDFs using pdf_extractor and file_search. Compare FY2023 vs FY2024 "
            "revenue, net income, operating expenses, and total assets, and identify any inconsistencies across "
            "reports. Use python_calculator to compute YoY percentage growth. Verify citations with "
            "citation_verifier and return a structured JSON + Markdown comparison table via structured_output "
            "containing keys: revenue_yoy_growth, net_income_yoy_growth, inconsistencies, comparison_table, citations."
        ),
        "required_tools": [
            "pdf_extractor",
            "file_search",
            "python_calculator",
            "citation_verifier",
            "structured_output",
        ],
        "expected_schema": {
            "required_keys": [
                "revenue_yoy_growth",
                "net_income_yoy_growth",
                "inconsistencies",
                "comparison_table",
                "citations",
            ],
            "output_format": "markdown_table",
        },
        "ground_truth": {
            "calculated_values": {
                "revenue_yoy_growth": 0.148,
                "net_income_yoy_growth": 0.2242,
            },
            "expected_keywords": ["FY2023", "FY2024", "revenue"],
            "min_citations": 3,
        },
        "grading_weights": DEFAULT_GRADING_WEIGHTS,
        "numeric_tolerance": 0.03,
        "is_predefined": True,
    },
    {
        "slug": "research-and-structured-memo",
        "name": "Task 4: Research and Structured Memo",
        "category": "memo",
        "description": (
            "Retrieve key financial, risk, and strategic facts from provided documents and author a "
            "structured executive analytical memo with grounded citations."
        ),
        "prompt_template": (
            "Research the uploaded financial reports using pdf_extractor and file_search. Synthesize key "
            "financial highlights, liquidity posture, operational risks, and strategic outlook. Verify all "
            "evidence with citation_verifier and produce a professional analytical memo using structured_output "
            "with keys: title, executive_summary, key_metrics, risks, recommendations, citations."
        ),
        "required_tools": [
            "pdf_extractor",
            "file_search",
            "citation_verifier",
            "structured_output",
        ],
        "expected_schema": {
            "required_keys": [
                "title",
                "executive_summary",
                "key_metrics",
                "risks",
                "recommendations",
                "citations",
            ],
            "output_format": "memo",
        },
        "ground_truth": {
            "expected_keywords": ["liquidity", "margin", "risk", "revenue"],
            "min_citations": 3,
        },
        "grading_weights": {
            "accuracy": 20.0,
            "calculation": 5.0,
            "tool_use": 15.0,
            "citation": 20.0,
            "completeness": 20.0,
            "format_compliance": 10.0,
            "reliability": 5.0,
            "efficiency": 5.0,
        },
        "numeric_tolerance": 0.03,
        "is_predefined": True,
    },
]


async def seed_database(session: AsyncSession) -> None:
    """Idempotently seed default frontier models and the 4 predefined benchmark tasks."""
    for model_data in DEFAULT_MODELS:
        existing = await session.scalar(
            select(ModelConfig).where(
                ModelConfig.provider == model_data["provider"],
                ModelConfig.model_identifier == model_data["model_identifier"],
            )
        )
        if not existing:
            resolved_key = resolve_provider_api_key(None, model_data["env_var_name"])
            is_configured = bool(resolved_key)
            session.add(
                ModelConfig(
                    **model_data,
                    is_configured=is_configured,
                    connection_status="configured" if is_configured else "unconfigured",
                )
            )
        else:
            resolved_key = resolve_provider_api_key(
                existing.encrypted_api_key, existing.env_var_name
            )
            existing.is_configured = bool(resolved_key)
            if not existing.is_configured:
                existing.connection_status = "unconfigured"
            elif existing.connection_status == "unconfigured":
                existing.connection_status = "configured"

    for task_data in PREDEFINED_TASKS:
        existing_task = await session.scalar(
            select(BenchmarkTask).where(BenchmarkTask.slug == task_data["slug"])
        )
        if not existing_task:
            session.add(BenchmarkTask(**task_data))

    await session.commit()
