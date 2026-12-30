"""Unit tests for OpenAI, Anthropic, and Google Gemini unified adapters."""

import pytest

from app.adapters.anthropic_adapter import AnthropicAdapter
from app.adapters.base import ModelMessage, ProviderAuthError, TokenUsage, ToolCallRequest
from app.adapters.gemini_adapter import GeminiAdapter
from app.adapters.openai_adapter import OpenAIAdapter


@pytest.mark.asyncio
async def test_unconfigured_adapters_report_honestly():
    for adapter in (
        OpenAIAdapter("gpt-4o", None),
        AnthropicAdapter("claude-3-5-sonnet-20241022", None),
        GeminiAdapter("gemini-2.5-flash", None),
    ):
        check = await adapter.validate_connection()
        assert check.valid is False
        assert check.status == "unconfigured"

        with pytest.raises(ProviderAuthError):
            await adapter.generate([ModelMessage(role="user", content="hi")], [])


def test_adapter_cost_estimation_and_formatting():
    openai = OpenAIAdapter("gpt-4o", "sk-test", input_cost_per_1k=0.0025, output_cost_per_1k=0.01)
    cost = openai.estimate_cost(TokenUsage(prompt_tokens=2000, completion_tokens=500, total_tokens=2500))
    assert cost == pytest.approx(0.01, rel=1e-4)

    msgs = [
        ModelMessage(role="system", content="System prompt"),
        ModelMessage(role="user", content="Extract revenue"),
        ModelMessage(
            role="assistant",
            content="",
            tool_calls=[ToolCallRequest(id="tc_1", name="pdf_extractor", arguments={})],
        ),
        ModelMessage(role="tool", content='{"success": true}', tool_call_id="tc_1", tool_name="pdf_extractor"),
    ]
    oa_msgs = openai._format_messages(msgs)
    assert len(oa_msgs) == 4
    assert oa_msgs[2]["tool_calls"][0]["function"]["name"] == "pdf_extractor"

    ant = AnthropicAdapter("claude-3-5-sonnet-20241022", "sk-ant-test")
    sys_p, ant_msgs = ant._format_messages(msgs)
    assert "System prompt" in sys_p
    assert ant_msgs[2]["content"][0]["type"] == "tool_result"

    gem = GeminiAdapter("gemini-2.5-flash", "AIza-test")
    g_sys, g_contents = gem._format_messages(msgs)
    assert "System prompt" in g_sys
    assert g_contents[1]["parts"][0]["functionCall"]["name"] == "pdf_extractor"
