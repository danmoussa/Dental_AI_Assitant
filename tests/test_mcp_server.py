"""End-to-end tests: a real MCP client talks to the server in-process (no network)."""

import asyncio
import json
from dataclasses import replace

import pytest
from mcp import Client

from chairside.config import get_settings
from chairside.mcp_server import build_server


@pytest.fixture
def server(tmp_path):
    settings = replace(get_settings(), feedback_file=tmp_path / "feedback.jsonl", teams_webhook_url="")
    return build_server(settings=settings), settings


def run(coro):
    return asyncio.run(coro)


async def _call(srv, tool, args):
    async with Client(srv) as client:
        return await client.call_tool(tool, args)


def test_lists_expected_tools(server):
    async def go():
        async with Client(server[0]) as client:
            return {t.name: t for t in (await client.list_tools()).tools}

    tools = run(go())
    assert set(tools) == {
        "search_guidelines", "check_request", "create_dentist_brief", "send_brief_to_dentist", "log_feedback",
    }
    assert tools["search_guidelines"].annotations.read_only_hint is True
    assert tools["send_brief_to_dentist"].annotations.read_only_hint is False


def test_search_returns_cited_passages_without_names(server):
    result = run(_call(server[0], "search_guidelines",
                       {"query": "patient Jane Doe is on blood thinners, extraction today"}))
    data = result.structured_content
    assert not result.is_error
    assert "Jane" not in data["query"]
    assert data["passages"][0]["source"] == "medical-history-and-escalation.md"


def test_search_flags_diagnosis_requests(server):
    data = run(_call(server[0], "search_guidelines", {"query": "is it an abscess?"})).structured_content
    assert "can't diagnose" in data["note"]


def test_send_requires_confirmation(server):
    args = {"situation": "Crown off", "needed": "See today?", "urgency": "today", "chart_number": "C-7"}
    preview = run(_call(server[0], "send_brief_to_dentist", args)).structured_content
    assert preview["mode"] == "preview" and preview["sent"] is False
    confirmed = run(_call(server[0], "send_brief_to_dentist", {**args, "confirm": True})).structured_content
    assert confirmed["mode"] == "dry_run"  # no webhook configured in tests


def test_invalid_urgency_is_rejected(server):
    result = run(_call(server[0], "create_dentist_brief",
                       {"situation": "x", "needed": "y", "urgency": "whenever"}))
    assert result.is_error


def test_feedback_is_saved_without_identifiers(server):
    srv, settings = server
    run(_call(srv, "log_feedback", {"question": "call (312) 555-0199 about autoclave", "helpful": False}))
    saved = json.loads(settings.feedback_file.read_text().splitlines()[0])
    assert "555" not in saved["question"] and saved["helpful"] is False


def test_resources_and_prompts(server):
    async def go():
        async with Client(server[0]) as client:
            index = await client.read_resource("guideline://index")
            doc = await client.read_resource("guideline://scheduling-rules.md")
            prompts = await client.list_prompts()
            return index, doc, prompts

    index, doc, prompts = run(go())
    assert "scheduling-rules.md" in json.loads(index.contents[0].text)
    assert doc.contents[0].text.startswith("# Scheduling Rules")
    assert {p.name for p in prompts.prompts} == {"answer_from_guidelines", "dentist_brief"}
