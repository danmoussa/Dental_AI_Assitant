"""Tests the agent loop with a fake LLM, so it runs without Azure or an API key.

The fake "model" first asks for search_guidelines, then answers using the tool result.
This proves the loop wiring: tool schema -> tool call through MCP -> result back to the model.
"""

import asyncio
import json
from types import SimpleNamespace as NS

from chairside.agent.azure_openai_agent import ask, mcp_tools_to_openai


class FakeLLM:
    def __init__(self):
        self.calls = []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, model, messages, tools, temperature):
        self.calls.append(messages)
        if len(self.calls) == 1:
            call = NS(id="call_1", function=NS(name="search_guidelines",
                                               arguments=json.dumps({"query": "autoclave log"})))
            return NS(choices=[NS(message=NS(content=None, tool_calls=[call]))], usage=None)
        tool_msg = next(m for m in messages if m["role"] == "tool")
        source = json.loads(tool_msg["content"])["passages"][0]["source"]
        return NS(choices=[NS(message=NS(content=f"Record every cycle. Source: {source}", tool_calls=None))],
                  usage=None)


def test_agent_calls_mcp_tool_and_cites_source():
    llm = FakeLLM()
    answer = asyncio.run(ask("How do we log autoclave cycles?", llm=llm))
    assert answer.endswith("Source: sterilization-and-instrument-processing.md")
    assert len(llm.calls) == 2


def test_agent_refuses_diagnosis_without_calling_the_model():
    llm = FakeLLM()
    answer = asyncio.run(ask("Is it an abscess?", llm=llm))
    assert "can't diagnose" in answer and llm.calls == []


def test_tool_schema_translation():
    tool = NS(name="t", description="d", input_schema={"type": "object", "properties": {}})
    assert mcp_tools_to_openai([tool])[0]["function"]["name"] == "t"
